import uuid

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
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
    transition,
)
from app.modules.organizations import repositories as repo
from app.modules.organizations.models import Organization
from app.modules.organizations.models import OrganizationRegistrationRequest as Request
from app.modules.organizations.models import OrganizationRequestAction as Action
from app.modules.organizations.schemas import (
    OrganizationRequestApprove,
    OrganizationRequestCreate,
    OrganizationRequestResponse,
    OrganizationRequestUpdate,
)
from app.modules.organizations.services.organizations import (
    active_organization,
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
                Request.location_id.in_(area_descendants(actor.user_id)),
            )
        )
        is None
    ):
        raise HTTPException(
            403, "Organization request is outside the assigned administrative area"
        )


async def history(
    db: AsyncSession,
    actor: WorkflowActor,
    row: Request,
    action: str,
    comment: str | None = None,
    previous: str | None = None,
) -> None:
    snapshot = {
        "status": row.status,
        "from": previous,
        "supporting_file_id": str(row.supporting_file_id)
        if row.supporting_file_id
        else None,
        "organization_type_id": str(row.organization_type_id),
        "location_id": str(row.location_id) if row.location_id else None,
    }
    db.add(
        Action(
            request_id=row.id,
            actor_user_id=actor.user_id,
            action=action,
            comment=comment,
            snapshot=snapshot,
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


async def attach(
    files: FileService, actor: WorkflowActor, identifier: uuid.UUID | None
) -> None:
    if identifier:
        await files.promote_file(
            actor, identifier, allowed_purposes={"ORGANIZATION_DOCUMENT"}
        )


async def submit(
    db: AsyncSession,
    actor: WorkflowActor,
    data: OrganizationRequestCreate,
    files: FileService,
) -> Request:
    async with mutation(db):
        await lock_users(db, actor.user_id)
        country_id = await validate_fields(
            db, data.organization_type_id, data.location_id, data.country_id
        )
        if await repo.duplicate(
            db,
            data.organization_name,
            data.organization_type_id,
            data.location_id,
            data.registration_number,
            country_id=country_id,
        ):
            raise HTTPException(
                409, "An organization matching this proposal already exists"
            )
        await attach(files, actor, data.supporting_file_id)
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
    async with mutation(db):
        await lock_users(db, actor.user_id)
        row = await owned(db, actor, identifier, lock=True)
        if row.status != "REVISION_REQUIRED":
            raise HTTPException(409, "Only revision-required requests can be edited")
        await attach(
            files,
            actor,
            data.supporting_file_id
            if "supporting_file_id" in data.model_fields_set
            else None,
        )
        await history(db, actor, row, "UPDATED")  # preserve previous document reference
        changes(row, data.model_dump(exclude_unset=True))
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
    return row


async def owner_action(
    db: AsyncSession, actor: WorkflowActor, identifier: uuid.UUID, action: str
) -> Request:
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
        require_comment(target, comment)
        if row.status != "PENDING":
            raise HTTPException(409, f"Cannot transition {row.status} to {target}")
        previous = row.status
        if target == "APPROVED":
            await validate_fields(
                db, row.organization_type_id, row.location_id, row.country_id
            )
            duplicate = await repo.duplicate(
                db,
                row.organization_name,
                row.organization_type_id,
                row.location_id,
                row.registration_number,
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
                    name=row.organization_name,
                    organization_type_id=row.organization_type_id,
                    location_id=row.location_id,
                    country_id=row.country_id,
                    registration_number=row.registration_number,
                    email=row.email,
                    phone=row.phone,
                    address_text=row.address_text,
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
