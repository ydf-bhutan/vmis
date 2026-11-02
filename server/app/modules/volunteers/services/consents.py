import uuid

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.modules.coordinators.services.scope import require_consent_scope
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
from app.modules.organizations import repositories as org_repo
from app.modules.organizations.models import OrganizationMembership
from app.modules.organizations.services.organizations import active_organization
from app.modules.volunteers import repositories as repo
from app.modules.volunteers.models import VolunteerConsent as Consent
from app.modules.volunteers.models import VolunteerConsentAction as Action
from app.modules.volunteers.schemas import ConsentCreate, ConsentResponse, ConsentUpdate
from app.shared.workflow_schemas import ActionRead


async def owned_current(
    db: AsyncSession, actor: WorkflowActor, *, lock: bool = False
) -> Consent:
    row = found(await repo.current_consent(db, actor.user_id), "Volunteer consent")
    if lock:
        row = found(
            await org_repo.get(db, Consent, row.id, lock=True), "Volunteer consent"
        )
    return row


async def detail(db: AsyncSession, row: Consent) -> ConsentResponse:
    actions = await db.scalars(
        select(Action)
        .where(Action.consent_id == row.id)
        .order_by(Action.created_at, Action.id)
    )
    return ConsentResponse.model_validate(row).model_copy(
        update={"actions": [ActionRead.model_validate(a) for a in actions]}
    )


async def history(
    db: AsyncSession,
    actor: WorkflowActor,
    row: Consent,
    action: str,
    comment: str | None = None,
    previous: str | None = None,
) -> None:
    db.add(
        Action(
            consent_id=row.id,
            actor_user_id=actor.user_id,
            action=action,
            comment=comment,
            document_file_id=row.document_file_id,
            snapshot={
                "status": row.status,
                "organization_id": str(row.organization_id)
                if row.organization_id
                else None,
            },
            created_at=now(),
        )
    )
    await emit(
        db,
        actor,
        "volunteer_consent",
        row.id,
        action,
        recipient=row.volunteer_user_id,
        data={"from": previous, "to": row.status},
    )
    if action in {"SUBMITTED", "RESUBMITTED"}:
        from app.modules.onboarding.models import WorkflowEvent

        db.add(
            WorkflowEvent(
                topic="volunteer_consent.REVIEW_REQUIRED",
                payload={
                    "entity_id": str(row.id),
                    "organization_id": str(row.organization_id)
                    if row.organization_id
                    else None,
                },
            )
        )


async def submit(
    db: AsyncSession, actor: WorkflowActor, data: ConsentCreate, files: FileService
) -> Consent:
    actor.require("volunteers.consents.manage_own")
    async with mutation(db):
        await lock_users(db, actor.user_id)
        current = await repo.current_consent(db, actor.user_id)
        if current and current.status != "REJECTED":
            raise HTTPException(
                409, "A current consent already exists; use its revision workflow"
            )
        membership = await org_repo.primary_membership(db, actor.user_id)
        org_id = data.organization_id or (
            membership.organization_id if membership else None
        )
        if org_id:
            member = await db.scalar(
                select(OrganizationMembership.id).where(
                    OrganizationMembership.user_id == actor.user_id,
                    OrganizationMembership.organization_id == org_id,
                    OrganizationMembership.status.in_(["PENDING", "ACTIVE"]),
                    OrganizationMembership.is_primary.is_(True),
                )
            )
            if member is None:
                raise HTTPException(
                    403, "Consent organization must match an owned primary affiliation"
                )
            await active_organization(db, org_id, lock=True)
        await files.promote_file(
            actor, data.document_file_id, allowed_purposes={"GUARDIAN_CONSENT"}
        )
        values = data.model_dump()
        values["organization_id"] = org_id
        if values["guardian_email"]:
            values["guardian_email"] = str(values["guardian_email"])
        row = Consent(**values, volunteer_user_id=actor.user_id, submitted_at=now())
        db.add(row)
        await db.flush()
        await history(db, actor, row, "SUBMITTED")
    return row


async def edit(
    db: AsyncSession, actor: WorkflowActor, data: ConsentUpdate, files: FileService
) -> Consent:
    actor.require("volunteers.consents.manage_own")
    async with mutation(db):
        await lock_users(db, actor.user_id)
        row = await owned_current(db, actor, lock=True)
        if row.status != "REVISION_REQUIRED":
            raise HTTPException(409, "Only revision-required consent may be edited")
        await history(db, actor, row, "UPDATED")
        if data.document_file_id:
            await files.promote_file(
                actor, data.document_file_id, allowed_purposes={"GUARDIAN_CONSENT"}
            )
        values = data.model_dump(exclude_unset=True)
        if values.get("guardian_email"):
            values["guardian_email"] = str(values["guardian_email"])
        changes(row, values)
    return row


async def resubmit(db: AsyncSession, actor: WorkflowActor) -> Consent:
    actor.require("volunteers.consents.manage_own")
    async with mutation(db):
        await lock_users(db, actor.user_id)
        row = await owned_current(db, actor, lock=True)
        previous = transition(row, "PENDING", allowed={"REVISION_REQUIRED"})
        row.submitted_at = now()
        row.reviewed_by_user_id = row.reviewed_at = row.review_comment = None
        await history(db, actor, row, "RESUBMITTED", previous=previous)
    return row


async def reviewer_detail(
    db: AsyncSession, actor: WorkflowActor, settings: Settings, identifier: uuid.UUID
) -> Consent:
    row = found(await org_repo.get(db, Consent, identifier), "Consent")
    permission = (
        "volunteers.consents.read_all"
        if "volunteers.consents.read_all" in actor.permissions
        else "volunteers.consents.read_scoped"
    )
    await require_consent_scope(db, actor, settings, identifier, permission)
    return row


async def review(
    db: AsyncSession,
    actor: WorkflowActor,
    settings: Settings,
    identifier: uuid.UUID,
    target: str,
    comment: str | None,
) -> Consent:
    permission = {
        "VERIFIED": "volunteers.consents.verify",
        "REVISION_REQUIRED": "volunteers.consents.request_revision",
        "REJECTED": "volunteers.consents.reject",
    }[target]
    existing = found(await org_repo.get(db, Consent, identifier), "Consent")
    uid = existing.volunteer_user_id
    async with mutation(db):
        await lock_users(db, actor.user_id, uid)
        row = found(await org_repo.get(db, Consent, identifier, lock=True), "Consent")
        if row.volunteer_user_id == actor.user_id:
            raise HTTPException(403, "Another reviewer must review your consent")
        await require_consent_scope(db, actor, settings, identifier, permission)
        require_comment(target, comment)
        previous = transition(row, target, allowed={"PENDING"})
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
                "VERIFIED": "VERIFIED",
                "REVISION_REQUIRED": "REVISION_REQUESTED",
                "REJECTED": "REJECTED",
            }[target],
            comment,
            previous,
        )
    return row
