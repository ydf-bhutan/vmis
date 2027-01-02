import uuid

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.modules.audit.services.capture import capture
from app.modules.coordinators.models import (
    AdministrativeAreaCoordinatorAssignment as ACA,
)
from app.modules.coordinators.models import CoordinatorApplication as Application
from app.modules.coordinators.models import CoordinatorApplicationAction as Action
from app.modules.coordinators.models import OrganizationCoordinatorAssignment as OCA
from app.modules.coordinators.repositories import assignments as repo
from app.modules.coordinators.repositories.eligibility import assignment_in_term
from app.modules.coordinators.schemas.application import (
    CoordinatorApplicationCreate,
    CoordinatorApplicationResponse,
    CoordinatorApplicationUpdate,
)
from app.modules.coordinators.services import drafts
from app.modules.coordinators.services.assignments import create_assignment, ensure_role
from app.modules.coordinators.services.scope import validate_area
from app.modules.files.services import FileService
from app.modules.onboarding.services.common import (
    WorkflowActor,
    changes,
    emit,
    found,
    lock_users,
    mutation,
    now,
    require_comment,
    require_submission_owner,
    transition,
)
from app.modules.organizations.models import OrganizationRegistrationRequest
from app.modules.organizations.repositories import organizations as org_repo
from app.modules.organizations.services.organizations import active_organization
from app.modules.users.models import UserProfile
from app.shared.workflow_schemas import ActionRead


async def owned(
    db: AsyncSession, actor: WorkflowActor, identifier: uuid.UUID, *, lock: bool = False
) -> Application:
    row = found(
        await org_repo.get(db, Application, identifier, lock=lock),
        "Coordinator application",
    )
    if row.applicant_user_id != actor.user_id:
        raise HTTPException(404, "Coordinator application not found")
    return row


async def detail(db: AsyncSession, row: Application) -> CoordinatorApplicationResponse:
    actions = await db.scalars(
        select(Action)
        .where(Action.application_id == row.id)
        .order_by(Action.created_at, Action.id)
    )
    return CoordinatorApplicationResponse.model_validate(row).model_copy(
        update={"actions": [ActionRead.model_validate(a) for a in actions]}
    )


async def history(
    db: AsyncSession,
    actor: WorkflowActor,
    row: Application,
    action: str,
    comment: str | None = None,
    previous: str | None = None,
    changed_fields: list[str] | None = None,
) -> None:
    db.add(
        Action(
            application_id=row.id,
            actor_user_id=actor.user_id,
            action=action,
            comment=comment,
            created_at=now(),
            snapshot={
                "status": row.status,
                "organization_id": str(row.organization_id)
                if row.organization_id
                else None,
                "administrative_area_id": str(row.administrative_area_id)
                if row.administrative_area_id
                else None,
                "supporting_file_id": str(row.supporting_file_id)
                if row.supporting_file_id
                else None,
                "psea_certificate_file_id": str(row.psea_certificate_file_id)
                if row.psea_certificate_file_id
                else None,
                "psea_status": row.psea_status,
                "psea_version": row.psea_version,
            },
        )
    )
    await emit(
        db,
        actor,
        "coordinator_application",
        row.id,
        action,
        recipient=row.applicant_user_id,
        data={
            "from": previous,
            "to": row.psea_status if action.startswith("PSEA_") else row.status,
            "application_type": row.application_type,
            "psea_version": row.psea_version,
            **(
                {"psea_required": True}
                if action == "APPROVED" and row.psea_certificate_file_id is None
                else {}
            ),
        },
        audit_changes=None
        if changed_fields is None
        else {"changed_fields": changed_fields},
        recorder=capture,
    )
    psea_review_required = action == "PSEA_SUBMITTED" or (
        action == "APPROVED" and row.psea_status == "PENDING"
    )
    if action in {"SUBMITTED", "RESUBMITTED"} or psea_review_required:
        from app.modules.onboarding.models import WorkflowEvent

        db.add(
            WorkflowEvent(
                topic="coordinator_application.REVIEW_REQUIRED",
                payload={
                    "entity_id": str(row.id),
                    "application_type": row.application_type,
                    **(
                        {"psea_version": row.psea_version}
                        if psea_review_required
                        else {}
                    ),
                },
            )
        )


async def validate_target(
    db: AsyncSession, actor: WorkflowActor, data: CoordinatorApplicationCreate
) -> uuid.UUID | None:
    if data.application_type == "ADMINISTRATIVE_AREA":
        assert data.administrative_area_id
        await validate_area(db, data.administrative_area_id)
        if await repo.assignment_exists(
            db, ACA, actor.user_id, data.administrative_area_id
        ):
            raise HTTPException(
                409, "Applicant already holds this administrative-area assignment"
            )
        return None
    org_id: uuid.UUID | None
    if data.organization_id:
        await active_organization(db, data.organization_id, lock=True)
        org_id = data.organization_id
    else:
        assert data.organization_registration_request_id
        request = found(
            await org_repo.get(
                db,
                OrganizationRegistrationRequest,
                data.organization_registration_request_id,
            ),
            "Organization request",
        )
        if request.applicant_user_id != actor.user_id:
            raise HTTPException(
                403, "Cannot apply through another person's organization request"
            )
        if request.status in {"REJECTED", "CANCELLED"}:
            raise HTTPException(409, "Related organization request is closed")
        org_id = request.approved_organization_id
        if org_id:
            await active_organization(db, org_id, lock=True)
    if org_id and await repo.assignment_exists(db, OCA, actor.user_id, org_id):
        raise HTTPException(409, "Applicant already holds this organization assignment")
    return org_id


async def attach(
    files: FileService,
    actor: WorkflowActor,
    file_id: uuid.UUID,
) -> None:
    await files.promote_file(actor, file_id, allowed_purposes={"COORDINATOR_DOCUMENT"})


async def submit(
    db: AsyncSession,
    actor: WorkflowActor,
    settings: Settings,
    data: CoordinatorApplicationCreate,
    files: FileService,
) -> Application:
    drafts.require_applicant(actor)
    if (
        settings.onboarding_require_verified_email_for_applications
        and not actor.email_verified
    ):
        raise HTTPException(
            403, "Verify your email before submitting a coordinator application"
        )
    async with mutation(db):
        await lock_users(db, actor.user_id)
        profile = await db.get(UserProfile, actor.user_id)
        if not profile or not all(
            (profile.first_name, profile.date_of_birth, profile.gender, profile.phone)
        ):
            raise HTTPException(
                422,
                "Complete your personal and contact details in your portfolio before submitting an application",
            )
        draft = await drafts.own(db, actor, data.draft_id) if data.draft_id else None
        if draft and (
            draft.version != data.draft_version
            or draft.kind
            != ("cluster" if data.application_type == "ORGANIZATION" else "dzongkhag")
        ):
            raise HTTPException(
                409, "Your application draft changed. Reload it before submitting."
            )
        target = await validate_target(db, actor, data)
        await attach(files, actor, data.supporting_file_id)
        values = data.model_dump(exclude={"draft_id", "draft_version"})
        if data.application_type == "ORGANIZATION":
            values["organization_id"] = target
        row = Application(**values, applicant_user_id=actor.user_id, submitted_at=now())
        db.add(row)
        await db.flush()
        await history(db, actor, row, "SUBMITTED")
        if draft:
            await db.delete(draft)
    return row


async def edit(
    db: AsyncSession,
    actor: WorkflowActor,
    settings: Settings,
    identifier: uuid.UUID,
    data: CoordinatorApplicationUpdate,
    files: FileService,
) -> Application:
    drafts.require_applicant(actor)
    async with mutation(db):
        await lock_users(db, actor.user_id)
        row = await owned(db, actor, identifier, lock=True)
        if row.status != "REVISION_REQUIRED":
            raise HTTPException(
                409, "Only revision-required applications may be edited"
            )
        values = data.model_dump(exclude_unset=True)
        await history(
            db,
            actor,
            row,
            "UPDATED",
            changed_fields=sorted(
                key for key, value in values.items() if getattr(row, key) != value
            ),
        )
        if (
            row.application_type != "ORGANIZATION"
            and values.get("organization_affiliation_confirmed") is not None
        ):
            raise HTTPException(
                422,
                "Organization affiliation applies only to organization applications",
            )
        if "supporting_file_id" in values:
            await attach(files, actor, values["supporting_file_id"])
        changes(row, values)
    return row


async def submit_psea(
    db: AsyncSession,
    actor: WorkflowActor,
    identifier: uuid.UUID,
    file_id: uuid.UUID,
    files: FileService,
) -> Application:
    async with mutation(db):
        await lock_users(db, actor.user_id)
        row = await owned(db, actor, identifier, lock=True)
        await require_submission_owner(
            db, row.applicant_user_id, "Coordinator application"
        )
        if row.status != "APPROVED":
            raise HTTPException(409, "Submit your PSEA certificate after approval.")
        if row.psea_certificate_file_id == file_id and row.psea_status == "PENDING":
            return row
        if row.psea_status not in {None, "REVISION_REQUIRED"}:
            raise HTTPException(409, "This PSEA certificate cannot be replaced.")
        if row.psea_certificate_file_id == file_id:
            raise HTTPException(422, "Upload a revised PSEA certificate.")
        if file_id == row.supporting_file_id:
            raise HTTPException(
                422, "Upload the PSEA certificate as a separate document."
            )
        file = await files.promote_file(
            actor, file_id, allowed_purposes={"COORDINATOR_DOCUMENT"}
        )
        if file.detected_mime_type != "application/pdf":
            raise HTTPException(422, "The PSEA certificate must be a PDF.")
        row.psea_certificate_file_id = file_id
        row.psea_status = "PENDING"
        row.psea_review_comment = None
        row.psea_version = (row.psea_version or 0) + 1
        await history(db, actor, row, "PSEA_SUBMITTED")
    return row


async def review_psea(
    db: AsyncSession,
    actor: WorkflowActor,
    identifier: uuid.UUID,
    target: str,
    version: int,
    comment: str | None,
) -> Application:
    permission, action = {
        "APPROVED": ("approve", "PSEA_APPROVED"),
        "REVISION_REQUIRED": ("request_revision", "PSEA_REVISION_REQUESTED"),
        "REJECTED": ("reject", "PSEA_REJECTED"),
    }[target]
    actor.require("coordinators.applications.read_all")
    actor.require(f"coordinators.applications.{permission}")
    require_comment(target, comment)
    existing = found(
        await org_repo.get(db, Application, identifier), "Coordinator application"
    )
    async with mutation(db):
        await lock_users(db, actor.user_id, existing.applicant_user_id)
        row = found(
            await org_repo.get(db, Application, identifier, lock=True),
            "Coordinator application",
        )
        await require_submission_owner(
            db, row.applicant_user_id, "Coordinator application"
        )
        if row.applicant_user_id == actor.user_id:
            raise HTTPException(
                403, "Another reviewer must review your PSEA certificate."
            )
        if (
            row.status != "APPROVED"
            or row.psea_status != "PENDING"
            or row.psea_version != version
        ):
            raise HTTPException(
                409, "This PSEA submission has changed. Refresh before reviewing it."
            )
        row.psea_status = target
        row.psea_review_comment = comment
        if target == "APPROVED":
            assignment_model, role_code = (
                (OCA, "CLUSTER_COORDINATOR")
                if row.application_type == "ORGANIZATION"
                else (ACA, "DZONGKHAG_COORDINATOR")
            )
            applicant_id = row.applicant_user_id
            if (
                applicant_id is not None
                and await db.scalar(
                    select(assignment_model.id).where(
                        assignment_model.source_application_id == row.id,
                        assignment_model.user_id == applicant_id,
                        assignment_in_term(assignment_model, now()),
                    )
                )
                is not None
            ):
                await ensure_role(db, actor, applicant_id, role_code)
        await history(db, actor, row, action, comment, previous="PENDING")
    return row


async def owner_action(
    db: AsyncSession, actor: WorkflowActor, identifier: uuid.UUID, action: str
) -> Application:
    # Someone who became an administrator can still cancel what they sent before.
    if action == "RESUBMITTED":
        drafts.require_applicant(actor)
    async with mutation(db):
        await lock_users(db, actor.user_id)
        row = await owned(db, actor, identifier, lock=True)
        previous = transition(
            row,
            "PENDING" if action == "RESUBMITTED" else "CANCELLED",
            allowed={"REVISION_REQUIRED"}
            if action == "RESUBMITTED"
            else {"PENDING", "REVISION_REQUIRED"},
        )
        if action == "RESUBMITTED":
            row.submitted_at = now()
            row.reviewed_by_user_id = row.reviewed_at = row.review_comment = None
        await history(db, actor, row, action, previous=previous)
    return row


async def review(
    db: AsyncSession,
    actor: WorkflowActor,
    settings: Settings,
    identifier: uuid.UUID,
    target: str,
    comment: str | None,
) -> Application:
    actor.require(
        {
            "APPROVED": "coordinators.applications.approve",
            "REVISION_REQUIRED": "coordinators.applications.request_revision",
            "REJECTED": "coordinators.applications.reject",
        }[target]
    )
    existing = found(
        await org_repo.get(db, Application, identifier), "Coordinator application"
    )
    applicant_id = existing.applicant_user_id
    async with mutation(db):
        await lock_users(db, actor.user_id, applicant_id)
        row = found(
            await org_repo.get(db, Application, identifier, lock=True),
            "Coordinator application",
        )
        if row.applicant_user_id is None:
            raise HTTPException(409, "Application has no current applicant account")
        await require_submission_owner(
            db, row.applicant_user_id, "Coordinator application"
        )
        if row.applicant_user_id == actor.user_id:
            raise HTTPException(
                403, "Another reviewer must review your coordinator application"
            )
        require_comment(target, comment)
        previous = transition(row, target, allowed={"PENDING"})
        if target == "APPROVED":
            if row.organization_registration_request_id:
                request = found(
                    await org_repo.get(
                        db,
                        OrganizationRegistrationRequest,
                        row.organization_registration_request_id,
                        lock=True,
                    ),
                    "Organization request",
                )
                if (
                    request.status != "APPROVED"
                    or request.approved_organization_id is None
                ):
                    raise HTTPException(
                        409, "Organization must be approved before coordinator approval"
                    )
                row.organization_id = request.approved_organization_id
            await create_assignment(
                db,
                actor,
                settings,
                row.applicant_user_id,
                organization_id=row.organization_id,
                area_id=row.administrative_area_id,
                application_id=row.id,
            )
        row.reviewed_by_user_id, row.reviewed_at, row.review_comment = (
            actor.user_id,
            now(),
            comment,
        )
        await history(
            db,
            actor,
            row,
            {
                "APPROVED": "APPROVED",
                "REVISION_REQUIRED": "REVISION_REQUESTED",
                "REJECTED": "REJECTED",
            }[target],
            comment,
            previous,
        )
    return row
