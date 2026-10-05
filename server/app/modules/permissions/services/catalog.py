from sqlalchemy.ext.asyncio import AsyncSession

from app.shared import PaginationMeta, PaginationParams
from app.modules.permissions.models import Permission
from app.modules.permissions.repositories.catalog import list_permissions


async def get_permissions(
    session: AsyncSession, pagination: PaginationParams
) -> tuple[list[Permission], PaginationMeta]:
    return await list_permissions(session, pagination)
