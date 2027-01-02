"""Roles a person may give to others."""

from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.permissions.repositories import get_user_permission_codes
from app.modules.roles.models import Role, RolePermission
from app.modules.users.models import User
from app.modules.users.services.management import (
    COORDINATOR_ROLES,
    user_has_active_role,
)
from app.modules.users.services.management_scope import is_limited


async def roles_assignable_by(
    actor: User,
    session: AsyncSession,
) -> tuple[Sequence[Role], set[str]]:
    statement = (
        select(Role)
        .options(selectinload(Role.permissions).selectinload(RolePermission.permission))
        .where(
            Role.is_active.is_(True),
            Role.code.not_in({*COORDINATOR_ROLES, "VOLUNTEER"}),
        )
    )
    if await is_limited(session, actor):
        statement = statement.where(Role.code == "USER")
    if not await user_has_active_role(session, actor.id, "ADMIN"):
        statement = statement.where(Role.code != "ADMIN")
    held = await get_user_permission_codes(session, actor.id)
    rows = (await session.scalars(statement.order_by(Role.name, Role.id))).all()
    return rows, held
