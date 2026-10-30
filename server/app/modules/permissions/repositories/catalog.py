from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.permissions.catalog import RETIRED_CODES
from app.modules.permissions.models import Permission
from app.shared import PaginationMeta, PaginationParams, paginate_statement


async def list_permissions(
    session: AsyncSession, pagination: PaginationParams
) -> tuple[list[Permission], PaginationMeta]:
    return await paginate_statement(
        session,
        select(Permission)
        .where(Permission.is_active.is_(True), Permission.code.not_in(RETIRED_CODES))
        .order_by(Permission.category, Permission.name, Permission.id),
        pagination,
    )
