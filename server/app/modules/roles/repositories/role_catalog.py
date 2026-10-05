from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.shared import PaginationMeta, PaginationParams, paginate_statement
from app.modules.roles.models import Role, RolePermission


async def list_roles(
    session: AsyncSession, pagination: PaginationParams
) -> tuple[list[Role], PaginationMeta]:
    return await paginate_statement(
        session,
        select(Role)
        .options(selectinload(Role.permissions).selectinload(RolePermission.permission))
        .order_by(Role.code),
        pagination,
    )
