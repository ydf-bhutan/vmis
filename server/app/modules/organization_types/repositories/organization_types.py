import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.organization_types.models import OrganizationType
from app.shared import PaginationMeta, PaginationParams, paginate_statement


async def get_organization_type(
    session: AsyncSession, type_id: uuid.UUID, *, for_update: bool = False
) -> OrganizationType | None:
    statement = select(OrganizationType).where(OrganizationType.id == type_id)
    if for_update:
        statement = statement.with_for_update()
    return await session.scalar(statement)


async def find_organization_type_by_name(
    session: AsyncSession, name: str, exclude_id: uuid.UUID | None = None
) -> OrganizationType | None:
    statement = select(OrganizationType).where(
        func.lower(OrganizationType.name) == name.lower()
    )
    if exclude_id is not None:
        statement = statement.where(OrganizationType.id != exclude_id)
    return await session.scalar(statement)


async def list_organization_types(
    session: AsyncSession,
    pagination: PaginationParams,
    search: str | None,
    is_active: bool | None,
    sort_by: str,
    sort_order: str,
) -> tuple[list[OrganizationType], PaginationMeta]:
    statement = select(OrganizationType)
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        statement = statement.where(
            or_(
                OrganizationType.name.ilike(pattern),
                OrganizationType.description.ilike(pattern),
            )
        )
    if is_active is not None:
        statement = statement.where(OrganizationType.is_active.is_(is_active))
    sort_columns = {
        "number": OrganizationType.number,
        "name": OrganizationType.name,
        "status": OrganizationType.is_active,
        "created_at": OrganizationType.created_at,
    }
    sort_column = sort_columns[sort_by]
    statement = statement.order_by(
        sort_column.desc() if sort_order == "desc" else sort_column.asc(),
        OrganizationType.id,
    )
    return await paginate_statement(session, statement, pagination)
