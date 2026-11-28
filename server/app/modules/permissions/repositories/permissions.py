import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.permissions.catalog import PERMISSION_GROUPS, effective_permissions
from app.modules.permissions.models import Permission
from app.modules.roles.models import Role, RolePermission, UserRole


async def get_user_permission_codes(
    session: AsyncSession, user_id: uuid.UUID
) -> set[str]:
    now = datetime.now(UTC)
    rows = await session.scalars(
        select(Permission.code)
        .join(RolePermission, RolePermission.permission_id == Permission.id)
        .join(Role, Role.id == RolePermission.role_id)
        .join(UserRole, UserRole.role_id == Role.id)
        .where(
            UserRole.user_id == user_id,
            Role.is_active.is_(True),
            Permission.is_active.is_(True),
            Permission.code.in_(PERMISSION_GROUPS),
            (UserRole.expires_at.is_(None)) | (UserRole.expires_at > now),
        )
        .distinct()
    )
    return effective_permissions(set(rows.all()))


async def user_has_active_role(
    session: AsyncSession,
    user_id: uuid.UUID,
    role_code: str,
    *,
    now: datetime | None = None,
) -> bool:
    current_time = now or datetime.now(UTC)
    return bool(
        await session.scalar(
            select(UserRole.user_id)
            .join(Role, Role.id == UserRole.role_id)
            .where(
                UserRole.user_id == user_id,
                Role.code == role_code,
                Role.is_active.is_(True),
                (UserRole.expires_at.is_(None)) | (UserRole.expires_at > current_time),
            )
            .limit(1)
        )
    )
