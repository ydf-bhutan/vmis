import uuid
from collections.abc import Sequence
from datetime import UTC, datetime

from sqlalchemy import literal, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.coordinators.repositories.eligibility import (
    effective_account_roles,
    effective_role_code,
)
from app.modules.permissions.catalog import (
    PERMISSION_GROUPS,
    effective_permissions,
    permission_groups_for,
)
from app.modules.permissions.models import Permission
from app.modules.roles.models import Role, RolePermission, UserRole


async def active_permissions(
    session: AsyncSession,
) -> Sequence[Permission]:
    rows = (
        await session.scalars(
            select(Permission).where(
                Permission.is_active.is_(True), Permission.code.in_(PERMISSION_GROUPS)
            )
        )
    ).all()
    return rows


# Grant individual operations only. Several permission groups also expand to writes.
PSEA_PENDING_READ_OPERATIONS = frozenset(
    {
        "coordinators.assignments.read_scoped",
        "events.read",
        "hours.read_others",
        "organizations.read_scoped",
        "organizations.memberships.read_scoped",
        "organizations.requests.read_scoped",
        "portfolio_records.read_scoped",
        "volunteers.consents.read_scoped",
        "volunteers.read_scoped",
    }
)


async def get_user_permission_codes(
    session: AsyncSession, user_id: uuid.UUID
) -> set[str]:
    now = datetime.now(UTC)
    effective_grants = (
        effective_account_roles(user_id, now, Permission.code)
        .join(RolePermission, RolePermission.role_id == Role.id)
        .join(Permission, Permission.id == RolePermission.permission_id)
        .where(Permission.is_active.is_(True), Permission.code.in_(PERMISSION_GROUPS))
        .distinct()
    )
    pending_grants = (
        select(Permission.code)
        .join(RolePermission, RolePermission.permission_id == Permission.id)
        .join(Role, Role.id == RolePermission.role_id)
        .join(UserRole, UserRole.role_id == Role.id)
        .where(
            UserRole.user_id == user_id,
            Role.code.in_({"CLUSTER_COORDINATOR", "DZONGKHAG_COORDINATOR"}),
            Role.is_active.is_(True),
            effective_role_code(Role.code, user_id, now).in_({"USER", "VOLUNTEER"}),
            (UserRole.expires_at.is_(None)) | (UserRole.expires_at > now),
            Permission.is_active.is_(True),
            Permission.code.in_(PERMISSION_GROUPS),
        )
        .distinct()
    )
    # Keep the two sources separate so pending grants never get expanded into writes.
    grants = await session.execute(
        effective_grants.add_columns(literal(True)).union_all(
            pending_grants.add_columns(literal(False))
        )
    )
    full: set[str] = set()
    pending: set[str] = set()
    for code, full_access in grants:
        (full if full_access else pending).add(code)
    return effective_permissions(full) | (
        effective_permissions(pending) & PSEA_PENDING_READ_OPERATIONS
    )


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
            effective_account_roles(user_id, current_time, Role.id)
            .where(Role.code == role_code)
            .limit(1)
        )
    )


def permission_users(code: str):
    """IDs of everyone whose current role grants the permission, as a subquery."""
    return (
        select(UserRole.user_id)
        .join(Role)
        .join(RolePermission, RolePermission.role_id == Role.id)
        .join(Permission, Permission.id == RolePermission.permission_id)
        .where(
            Role.is_active.is_(True),
            Permission.code.in_(permission_groups_for(code)),
            Permission.is_active.is_(True),
            or_(UserRole.expires_at.is_(None), UserRole.expires_at > datetime.now(UTC)),
        )
        .correlate(None)
    )
