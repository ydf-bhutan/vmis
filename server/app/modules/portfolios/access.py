"""Which staff views of one person the current actor can open."""

import uuid

from fastapi import HTTPException
from sqlalchemy import exists, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.coordinators.models import (
    AdministrativeAreaCoordinatorAssignment as ACA,
)
from app.modules.coordinators.models import OrganizationCoordinatorAssignment as OCA
from app.modules.coordinators.services.scope import authorized_volunteers
from app.modules.onboarding.services.common import WorkflowActor, found
from app.modules.users.models import User
from app.modules.users.services.management_scope import require_target


def coordinator_accounts():
    return select(User).where(
        User.deleted_at.is_(None),
        or_(
            exists(select(OCA.id).where(OCA.user_id == User.id)),
            exists(select(ACA.id).where(ACA.user_id == User.id)),
        ),
    )


async def can_view_volunteer_profile(
    db: AsyncSession, actor: WorkflowActor, user_id: uuid.UUID
) -> bool:
    if not actor.permissions & {"volunteers.read_all", "volunteers.read_scoped"}:
        return False
    return (
        await db.scalar(
            authorized_volunteers(actor, read_only=True)
            .where(User.id == user_id)
            .with_only_columns(User.id)
        )
        is not None
    )


async def can_view_coordinator_profile(
    db: AsyncSession, actor: WorkflowActor, user_id: uuid.UUID
) -> bool:
    if "coordinators.assignments.read" not in actor.permissions:
        return False
    return (
        await db.scalar(
            coordinator_accounts().where(User.id == user_id).with_only_columns(User.id)
        )
        is not None
    )


def can_manage_profile(actor: WorkflowActor) -> bool:
    """Private details such as CID need an administrator, not just users.read."""
    return "ADMIN" in actor.roles and "users.read" in actor.permissions


async def managed_profile_user(
    db: AsyncSession, actor: WorkflowActor, user_id: uuid.UUID
) -> User:
    actor.require_role("ADMIN")
    actor.require("users.read")
    return found(
        await db.scalar(
            select(User).where(User.id == user_id, User.deleted_at.is_(None))
        ),
        "User",
    )


async def can_view_account(
    db: AsyncSession, actor: WorkflowActor, user_id: uuid.UUID
) -> bool:
    if "users.read" not in actor.permissions:
        return False
    viewer = await db.get(User, actor.user_id)
    if viewer is None:
        return False
    try:
        await require_target(db, viewer, user_id)
    except HTTPException:
        return False
    return True
