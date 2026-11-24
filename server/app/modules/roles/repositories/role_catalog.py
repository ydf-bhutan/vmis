from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.roles.defaults import LEGACY_ROLE_CODES
from app.modules.roles.models import Role, RolePermission
from app.shared import PaginationMeta, PaginationParams, paginate_statement


async def list_roles(
    session: AsyncSession, pagination: PaginationParams
) -> tuple[list[Role], PaginationMeta]:
    return await paginate_statement(
        session,
        select(Role)
        .where(Role.code.not_in(LEGACY_ROLE_CODES))
        .options(selectinload(Role.permissions).selectinload(RolePermission.permission))
        .order_by(Role.code),
        pagination,
    )
