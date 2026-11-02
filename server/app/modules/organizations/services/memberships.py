import uuid

from fastapi import HTTPException
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.modules.coordinators.services.scope import require_organization_scope
from app.modules.onboarding.services.common import (
    WorkflowActor,
    emit,
    found,
    lock_users,
    mutation,
    now,
    require_comment,
    transition,
)
from app.modules.organizations import repositories as repo
from app.modules.organizations.models import OrganizationMembership as Membership
from app.modules.organizations.schemas import MembershipCreate
from app.modules.organizations.services.organizations import active_organization


async def make_primary(db: AsyncSession, row: Membership) -> None:
    with db.no_autoflush:
        await db.execute(
            update(Membership)
            .where(
                Membership.user_id == row.user_id,
                Membership.status == "ACTIVE",
                Membership.is_primary.is_(True),
                Membership.id != row.id,
            )
            .values(is_primary=False)
        )
    row.is_primary = True


async def submit(
    db: AsyncSession, actor: WorkflowActor, settings: Settings, data: MembershipCreate
) -> Membership:
    actor.require("organizations.memberships.create_own")
    async with mutation(db):
        await lock_users(db, actor.user_id)
        await active_organization(db, data.organization_id, lock=True)
        row = Membership(
            user_id=actor.user_id,
            organization_id=data.organization_id,
            is_primary=data.is_primary,
            status="PENDING"
            if settings.organization_membership_requires_verification
            else "ACTIVE",
        )
        if row.status == "ACTIVE":
            if row.is_primary:
                # Release an existing primary slot before inserting the new active row.
                await db.execute(
                    update(Membership)
                    .where(
                        Membership.user_id == actor.user_id,
                        Membership.status == "ACTIVE",
                        Membership.is_primary.is_(True),
                    )
                    .values(is_primary=False)
                )
            row.joined_at = now()
        db.add(row)
        await db.flush()
        await emit(
            db,
            actor,
            "organization_membership",
            row.id,
            "SUBMITTED",
            recipient=actor.user_id,
            data={"status": row.status, "organization_id": str(row.organization_id)},
        )
    return row


async def review(
    db: AsyncSession,
    actor: WorkflowActor,
    identifier: uuid.UUID,
    approve: bool,
    comment: str | None,
) -> Membership:
    row = found(await repo.get(db, Membership, identifier), "Membership")
    uid = row.user_id
    async with mutation(db):
        await lock_users(db, uid, actor.user_id)
        row = found(await repo.get(db, Membership, identifier, lock=True), "Membership")
        if row.user_id == actor.user_id:
            raise HTTPException(
                403, "Another reviewer must review your organization affiliation"
            )
        await require_organization_scope(
            db, actor, row.organization_id, "organizations.memberships.review"
        )
        await active_organization(db, row.organization_id, lock=True)
        require_comment("REMOVED" if not approve else "ACTIVE", comment)
        previous = transition(
            row, "ACTIVE" if approve else "REMOVED", allowed={"PENDING"}
        )
        if approve:
            if row.is_primary:
                await make_primary(db, row)
            row.joined_at, row.approved_by_user_id = now(), actor.user_id
        else:
            row.left_at, row.is_primary = now(), False
        await emit(
            db,
            actor,
            "organization_membership",
            row.id,
            "APPROVED" if approve else "REJECTED",
            recipient=row.user_id,
            data={
                "from": previous,
                "to": row.status,
                "organization_id": str(row.organization_id),
            },
        )
    return row


async def owner_action(
    db: AsyncSession, actor: WorkflowActor, identifier: uuid.UUID, primary: bool
) -> Membership:
    async with mutation(db):
        await lock_users(db, actor.user_id)
        row = found(await repo.get(db, Membership, identifier, lock=True), "Membership")
        if row.user_id != actor.user_id:
            raise HTTPException(404, "Membership not found")
        if primary:
            if row.status != "ACTIVE":
                raise HTTPException(409, "Only an active membership can be primary")
            await make_primary(db, row)
        else:
            transition(row, "LEFT", allowed={"ACTIVE", "PENDING"})
            row.left_at, row.is_primary = now(), False
        await emit(
            db,
            actor,
            "organization_membership",
            row.id,
            "PRIMARY_CHANGED" if primary else "LEFT",
            recipient=actor.user_id,
        )
    return row
