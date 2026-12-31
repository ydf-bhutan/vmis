import uuid
from datetime import UTC, datetime

from sqlalchemy import exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.coordinators.repositories.eligibility import effective_account_roles
from app.modules.permissions.catalog import PERMISSION_GROUPS
from app.modules.permissions.models import Permission
from app.modules.roles.defaults import LEGACY_ROLE_CODES
from app.modules.roles.models import Role, RolePermission, UserRole
from app.modules.users.models import User


async def get_default_role(session: AsyncSession) -> Role:
    role = await session.scalar(
        select(Role).where(Role.code == "USER", Role.is_active.is_(True))
    )
    if role is None:
        raise RuntimeError("User role is unavailable; apply the RBAC migration")
    return role


async def get_participant_role(session: AsyncSession, user: User) -> Role:
    if user.volunteer_enrolled_at is None:
        return await get_default_role(session)
    role = await session.scalar(
        select(Role).where(Role.code == "VOLUNTEER", Role.is_active.is_(True))
    )
    if role is None:
        raise RuntimeError("Volunteer role is unavailable; apply the RBAC migration")
    return role


async def assign_account_role(
    session: AsyncSession,
    user_id: uuid.UUID,
    role: Role,
    *,
    assigned_by: uuid.UUID | None = None,
    coordinator_assignment: bool = False,
) -> UserRole:
    """Replace the role under the caller's user lock."""
    assignment = await session.scalar(
        select(UserRole).where(UserRole.user_id == user_id)
    )
    if assignment is None:
        assignment = UserRole(user_id=user_id)
        session.add(assignment)
    current = datetime.now(UTC)
    # Reassigning the role someone already holds keeps the date they received it,
    # which decides what counts as an administrator's own service.
    if assignment.role_id != role.id or (
        assignment.expires_at is not None and assignment.expires_at <= current
    ):
        assignment.assigned_at = current
    assignment.role_id = role.id
    assignment.role = role
    assignment.assigned_by_user_id = assigned_by
    assignment.expires_at = None
    assignment.granted_by_assignment = coordinator_assignment
    return assignment


def audience_role_available():
    return Role.is_active.is_(True)


async def audience_role_ids(
    session: AsyncSession, user_id: uuid.UUID
) -> set[uuid.UUID]:
    account_roles = effective_account_roles(user_id, datetime.now(UTC), Role.id)
    volunteer_audience = select(Role.id).where(
        Role.code == "VOLUNTEER",
        exists(
            select(User.id).where(
                User.id == user_id, User.volunteer_enrolled_at.is_not(None)
            )
        ),
    )
    return set(await session.scalars(account_roles.union_all(volunteer_audience)))


async def get_role(
    session: AsyncSession, role_id: uuid.UUID, *, for_update: bool = False
) -> Role | None:
    statement = (
        select(Role)
        .where(Role.id == role_id, Role.code.not_in(LEGACY_ROLE_CODES))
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
                    Permission.code.in_(PERMISSION_GROUPS),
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
