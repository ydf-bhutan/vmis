"""Keep at least one administrator who can sign in."""

import uuid

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.onboarding.services.common import lock_users
from app.modules.users.models import User, UserStatus
from app.modules.users.repositories.administrators import (
    another_administrator_exists,
    has_administrator_role,
    lock_administrators,
)


async def is_only_administrator(db: AsyncSession, user_id: uuid.UUID) -> bool:
    return await has_administrator_role(
        db, user_id
    ) and not await another_administrator_exists(db, user_id)


async def require_another_administrator(
    db: AsyncSession, user_id: uuid.UUID, before: str
) -> None:
    """Refuse a change that would leave nobody able to administer VMIS.

    Call it before any change that stops this account from being a usable
    administrator, while holding the account's row lock. The shared lock is held
    until commit, so two administrators cannot remove each other at once.
    """
    if not await has_administrator_role(db, user_id):
        return
    await lock_administrators(db)
    if not await another_administrator_exists(db, user_id):
        raise HTTPException(
            409,
            "This is the only active administrator account. "
            f"Add another administrator before {before}.",
        )


async def lock_managed_account(
    db: AsyncSession, actor: User, user_id: uuid.UUID
) -> None:
    """Lock both accounts in one order, then check the actor was not just removed."""
    await lock_users(db, actor.id, user_id)
    if actor.deleted_at is not None or actor.status != UserStatus.ACTIVE:
        raise HTTPException(401, "Acting account is unavailable")
