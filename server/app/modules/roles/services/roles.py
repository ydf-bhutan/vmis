from sqlalchemy.ext.asyncio import AsyncSession

from app.shared import PaginationMeta, PaginationParams
from app.modules.roles.models import Role
from app.modules.roles.repositories.role_catalog import list_roles


async def get_roles(
    session: AsyncSession, pagination: PaginationParams
) -> tuple[list[Role], PaginationMeta]:
    return await list_roles(session, pagination)
