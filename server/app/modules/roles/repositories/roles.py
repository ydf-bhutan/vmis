import uuid

from sqlalchemy import exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.permissions.catalog import RETIRED_CODES
from app.modules.permissions.models import Permission
from app.modules.roles.models import Role, RolePermission, UserRole


async def get_volunteer_role(session: AsyncSession) -> Role:
    role = await session.scalar(
        select(Role).where(Role.code == "VOLUNTEER", Role.is_active.is_(True))
    )
    if role is None:
        raise RuntimeError("VOLUNTEER role is not seeded; run the RBAC seeder")
    return role


async def get_role(
    session: AsyncSession, role_id: uuid.UUID, *, for_update: bool = False
) -> Role | None:
    statement = (
        select(Role)
        .where(Role.id == role_id)
        .options(selectinload(Role.permissions).selectinload(RolePermission.permission))
    )
    if for_update:
        statement = statement.with_for_update()
    return await session.scalar(statement)


async def find_role_duplicate(
    session: AsyncSession,
    code: str,
    name: str,
    exclude_id: uuid.UUID | None = None,
) -> Role | None:
    statement = select(Role).where(
        or_(
            func.lower(Role.code) == code.lower(), func.lower(Role.name) == name.lower()
        )
    )
    if exclude_id is not None:
        statement = statement.where(Role.id != exclude_id)
    return await session.scalar(statement)


async def get_permissions_by_ids(
    session: AsyncSession, permission_ids: list[uuid.UUID]
) -> list[Permission]:
    if not permission_ids:
        return []
    return list(
        (
            await session.scalars(
                select(Permission).where(
                    Permission.id.in_(permission_ids),
                    Permission.is_active.is_(True),
                    Permission.code.not_in(RETIRED_CODES),
                )
            )
        ).all()
    )


async def role_has_users(session: AsyncSession, role_id: uuid.UUID) -> bool:
    return bool(
        await session.scalar(select(exists().where(UserRole.role_id == role_id)))
    )


async def count_role_users(
    session: AsyncSession, role_ids: list[uuid.UUID]
) -> dict[uuid.UUID, int]:
    if not role_ids:
        return {}
    rows = (
        await session.execute(
            select(UserRole.role_id, func.count(UserRole.user_id))
            .where(UserRole.role_id.in_(role_ids))
            .group_by(UserRole.role_id)
        )
    ).all()
    return {role_id: count for role_id, count in rows}
