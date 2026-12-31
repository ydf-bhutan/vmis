import uuid
from typing import Any

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.modules.audit.services.capture import capture
from app.modules.coordinators.services.scope import area_descendants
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
from app.modules.organizations.models import Organization
from app.modules.organizations.models import OrganizationRegistrationRequest as Request
from app.modules.organizations.models import OrganizationRequestAction as Action
from app.modules.organizations.repositories import organizations as repo
from app.modules.organizations.schemas.details import DETAIL_FIELDS
from app.modules.organizations.schemas.registration import (
    OrganizationRequestApprove,
    OrganizationRequestCreate,
    OrganizationRequestResponse,
    OrganizationRequestUpdate,
)
from app.modules.organizations.services.details import (
    attach_certificate,
    validate_details,
)
from app.modules.organizations.services.logos import attach_logo
from app.modules.organizations.services.organizations import (
    active_organization,
    audit_identity,
    validate_fields,
)
from app.shared.workflow_schemas import ActionRead


async def detail(db: AsyncSession, row: Request) -> OrganizationRequestResponse:
    actions = list(
        (
            await db.scalars(
                select(Action)
                .where(Action.request_id == row.id)
                .order_by(Action.created_at, Action.id)
            )
        ).all()
    )
    return OrganizationRequestResponse.model_validate(row).model_copy(
        update={"actions": [ActionRead.model_validate(a) for a in actions]}
    )


async def owned(
    db: AsyncSession, actor: WorkflowActor, identifier: uuid.UUID, *, lock: bool = False
) -> Request:
    actor.require("profile.read")
    row = found(
        await repo.get(db, Request, identifier, lock=lock), "Organization request"
    )
    if row.applicant_user_id != actor.user_id:
        raise HTTPException(404, "Organization request not found")
    return row


async def review_scope(
    db: AsyncSession,
    actor: WorkflowActor,
    settings: Settings,
    row: Request,
    permission: str,
) -> None:
    actor.require(permission)
    await require_submission_owner(
        db, row.applicant_user_id, "Organization / Institution request"
    )
    if (
        permission.endswith(("read_all", "read_scoped"))
    ) and "organizations.requests.read_all" in actor.permissions:
        return
    if "organizations.requests.review" in actor.permissions:
        return
    if not settings.onboarding_area_can_review_organizations:
        raise HTTPException(
            403, "Organization review is restricted to authorized administrators"
        )
    if (
        row.location_id is None
        or await db.scalar(
            select(Request.id).where(
                Request.id == row.id,
                Request.location_id.in_(
                    area_descendants(
                        actor.user_id,
                        read_only=permission == "organizations.requests.read_scoped",
                    )
                ),
            )
        )
        is None
    ):
        raise HTTPException(
            403, "Organization request is outside the assigned administrative area"
        )


def review_snapshot(row: Request) -> dict[str, Any]:
    return {
        **{
            name: str(getattr(row, name))
            if name == "registration_certificate_file_id" and getattr(row, name)
            else getattr(row, name)
            for name in DETAIL_FIELDS
        },
        "status": row.status,
        "logo_file_id": str(row.logo_file_id) if row.logo_file_id else None,
        "supporting_file_id": str(row.supporting_file_id)
        if row.supporting_file_id
        else None,
        "organization_type_id": str(row.organization_type_id),
        "location_id": str(row.location_id) if row.location_id else None,
    }


async def history(
    db: AsyncSession,
    actor: WorkflowActor,
    row: Request,
    action: str,
    comment: str | None = None,
    previous: str | None = None,
    *,
    snapshot: dict[str, Any] | None = None,
    audit_changes: dict[str, Any] | None = None,
) -> None:
    db.add(
        Action(
            request_id=row.id,
            actor_user_id=actor.user_id,
            action=action,
            comment=comment,
            snapshot={
                **(review_snapshot(row) if snapshot is None else snapshot),
                "from": previous,
            },
            created_at=now(),
        )
    )
    await emit(
        db,
        actor,
        "organization_request",
        row.id,
        action,
        recipient=row.applicant_user_id,
        data={
            "from": previous,
            "to": row.status,
            "approved_organization_id": str(row.approved_organization_id)
            if row.approved_organization_id
            else None,
        },
        recorder=capture,
        audit_changes=audit_changes,
    )
    if action in {"SUBMITTED", "RESUBMITTED"}:
        from app.modules.onboarding.models import WorkflowEvent

        db.add(
            WorkflowEvent(
                topic="organization_request.REVIEW_REQUIRED",
                payload={
                    "entity_id": str(row.id),
                    "location_id": str(row.location_id) if row.location_id else None,
                },
            )
        )


async def submit(
    db: AsyncSession,
    actor: WorkflowActor,
    data: OrganizationRequestCreate,
    files: FileService,
) -> Request:
    actor.require("profile.read")
    actor.require("profile.update")
    async with mutation(db):
        return await apply_submission(db, actor, data, files)


async def apply_submission(
    db: AsyncSession,
    actor: WorkflowActor,
    data: OrganizationRequestCreate,
    files: FileService,
) -> Request:
    """Apply a proposal inside the caller-owned transaction."""
    await lock_users(db, actor.user_id)
    country_id = await validate_fields(
        db, data.organization_type_id, data.location_id, data.country_id
    )
    if await repo.duplicate(
        db,
        data.organization_name,
        data.organization_type_id,
        data.location_id,
        country_id=country_id,
    ):
        raise HTTPException(
            409, "An organization matching this proposal already exists"
        )
    await attach_certificate(files, actor, data.registration_certificate_file_id)
    await attach_logo(files, actor, data.logo_file_id)
    values = data.model_dump()
    values["country_id"] = country_id
    if values["email"]:
        values["email"] = str(values["email"])
    row = Request(**values, applicant_user_id=actor.user_id, submitted_at=now())
    db.add(row)
    await db.flush()
    await history(db, actor, row, "SUBMITTED")
    return row


async def edit(
    db: AsyncSession,
    actor: WorkflowActor,
    identifier: uuid.UUID,
    data: OrganizationRequestUpdate,
    files: FileService,
) -> Request:
    actor.require("profile.update")
    async with mutation(db):
        await lock_users(db, actor.user_id)
        row = await owned(db, actor, identifier, lock=True)
        if row.status != "REVISION_REQUIRED":
            raise HTTPException(409, "Only revision-required requests can be edited")
        if (
            "logo_file_id" in data.model_fields_set
            and data.logo_file_id != row.logo_file_id
        ):
            await attach_logo(files, actor, data.logo_file_id)
        snapshot = review_snapshot(row)
        before = audit_identity(row, row.organization_name)
        previous_certificate = row.registration_certificate_file_id
        changes(row, data.model_dump(exclude_unset=True))
        validate_details(row, require_status=True)
        if row.registration_certificate_file_id != previous_certificate:
            await attach_certificate(files, actor, row.registration_certificate_file_id)
        if (
            "location_id" in data.model_fields_set
            and "country_id" not in data.model_fields_set
            and row.location_id
        ):
            row.country_id = None
        with db.no_autoflush:
            row.country_id = await validate_fields(
                db, row.organization_type_id, row.location_id, row.country_id
            )
        after = audit_identity(row, row.organization_name)
        changed_identity = [key for key in before if before[key] != after[key]]
        await history(
            db,
            actor,
            row,
            "UPDATED",
            snapshot=snapshot,
            audit_changes={
                "fields": sorted(data.model_fields_set),
                "before": {key: before[key] for key in changed_identity},
                "after": {key: after[key] for key in changed_identity},
            },
        )
    return row


async def owner_action(
    db: AsyncSession, actor: WorkflowActor, identifier: uuid.UUID, action: str
) -> Request:
    actor.require("profile.update")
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
            validate_details(row, require_status=True)
            await validate_fields(
                db, row.organization_type_id, row.location_id, row.country_id
            )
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
    approval: OrganizationRequestApprove | None = None,
) -> Request:
    permission = {
        "APPROVED": "organizations.requests.approve",
        "REJECTED": "organizations.requests.reject",
        "REVISION_REQUIRED": "organizations.requests.request_revision",
    }[target]
    row = found(await repo.get(db, Request, identifier), "Organization request")
    owner_id = row.applicant_user_id
    async with mutation(db):
        await lock_users(db, actor.user_id, owner_id)
        row = found(
            await repo.get(db, Request, identifier, lock=True), "Organization request"
        )
        await review_scope(db, actor, settings, row, permission)
        if row.applicant_user_id == actor.user_id:
            raise HTTPException(403, "Another reviewer must review your request")
        require_comment(target, comment)
        if row.status != "PENDING":
            raise HTTPException(409, f"Cannot transition {row.status} to {target}")
        previous = row.status
        if target == "APPROVED":
            validate_details(row, require_status=True)
            await validate_fields(
                db, row.organization_type_id, row.location_id, row.country_id
            )
            duplicate = await repo.duplicate(
                db,
                row.organization_name,
                row.organization_type_id,
                row.location_id,
                country_id=row.country_id,
            )
            if approval and approval.existing_organization_id:
                org = await active_organization(
                    db, approval.existing_organization_id, lock=True
                )
                if duplicate is None or duplicate.id != org.id:
                    raise HTTPException(
                        409,
                        "Reviewer resolution must select the actual matching organization",
                    )
            elif duplicate:
                raise HTTPException(
                    409,
                    "Potential duplicate organization; explicitly select the matching official record",
                )
            else:
                org = Organization(
                    **{name: getattr(row, name) for name in DETAIL_FIELDS},
                    name=row.organization_name,
                    organization_type_id=row.organization_type_id,
                    location_id=row.location_id,
                    country_id=row.country_id,
                    email=row.email,
                    phone=row.phone,
                    logo_file_id=row.logo_file_id,
                    created_by_user_id=row.applicant_user_id,
                    approved_by_user_id=actor.user_id,
                    approved_at=now(),
                )
                db.add(org)
                await db.flush()
                await emit(
                    db,
                    actor,
                    "organization",
                    org.id,
                    "CREATED_FROM_REQUEST",
                    data={"request_id": str(row.id)},
                    recorder=capture,
                    audit_changes={
                        "request_id": str(row.id),
                        "after": {
                            **audit_identity(org, org.name),
                            "status": org.status,
                        },
                    },
                )
            row.approved_organization_id = org.id
            from app.modules.coordinators.models import (
                CoordinatorApplication,
                CoordinatorApplicationAction,
            )

            applications = list(
                (
                    await db.scalars(
                        select(CoordinatorApplication)
                        .where(
                            CoordinatorApplication.organization_registration_request_id
                            == row.id,
                            CoordinatorApplication.status.in_(
                                ["PENDING", "REVISION_REQUIRED"]
                            ),
                        )
                        .with_for_update()
                    )
                ).all()
            )
            for application in applications:
                application.organization_id = org.id
                db.add(
                    CoordinatorApplicationAction(
                        application_id=application.id,
                        actor_user_id=actor.user_id,
                        action="TARGET_RESOLVED",
                        snapshot={"organization_id": str(org.id)},
                        created_at=now(),
                    )
                )
        row.status = target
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
                "REJECTED": "REJECTED",
                "REVISION_REQUIRED": "REVISION_REQUESTED",
            }[target],
            comment,
            previous,
        )
    return row
