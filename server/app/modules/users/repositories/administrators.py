"""Who can still administer VMIS."""

import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.roles.models import Role, UserRole
from app.modules.users.models import User, UserStatus

# Transaction-level lock taken before an administrator is removed.
ADMINISTRATOR_LOCK = 90721025


async def has_administrator_role(db: AsyncSession, user_id: uuid.UUID) -> bool:
    return bool(
        await db.scalar(
            select(UserRole.user_id)
            .join(Role, Role.id == UserRole.role_id)
            .where(UserRole.user_id == user_id, Role.code == "ADMIN")
        )
    )


async def another_administrator_exists(db: AsyncSession, user_id: uuid.UUID) -> bool:
    """Whether anyone else can sign in and act as an administrator now.

    Invited, unverified, deactivated, deleted and expired accounts do not count.
    """
    return bool(
        await db.scalar(
            select(User.id)
            .join(UserRole, UserRole.user_id == User.id)
            .join(Role, Role.id == UserRole.role_id)
            .where(
                User.id != user_id,
                User.status == UserStatus.ACTIVE,
                User.deleted_at.is_(None),
                User.email_verified_at.is_not(None),
                Role.code == "ADMIN",
                Role.is_active.is_(True),
                or_(UserRole.expires_at.is_(None), UserRole.expires_at > func.now()),
            )
            .limit(1)
        )
    )


async def lock_administrators(db: AsyncSession) -> None:
    await db.execute(select(func.pg_advisory_xact_lock(ADMINISTRATOR_LOCK)))
