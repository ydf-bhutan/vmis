import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.sdgs.models import SDG
from app.shared import PaginationMeta, PaginationParams, paginate_statement


async def get_sdg(
    session: AsyncSession, sdg_id: uuid.UUID, *, for_update: bool = False
) -> SDG | None:
    statement = select(SDG).where(SDG.id == sdg_id)
    if for_update:
        statement = statement.with_for_update()
    return await session.scalar(statement)


async def find_sdg_by_number(
    session: AsyncSession, number: int, exclude_id: uuid.UUID | None = None
) -> SDG | None:
    statement = select(SDG).where(SDG.number == number)
    if exclude_id is not None:
        statement = statement.where(SDG.id != exclude_id)
    return await session.scalar(statement)


async def find_sdg_by_name(
    session: AsyncSession, name: str, exclude_id: uuid.UUID | None = None
) -> SDG | None:
    statement = select(SDG).where(func.lower(SDG.name) == name.lower())
    if exclude_id is not None:
        statement = statement.where(SDG.id != exclude_id)
    return await session.scalar(statement)


async def get_next_sdg_number(session: AsyncSession) -> int:
    return (await session.scalar(select(func.max(SDG.number))) or 0) + 1


async def list_sdgs(
    session: AsyncSession,
    pagination: PaginationParams,
    search: str | None,
    is_active: bool | None,
    sort_by: str,
    sort_order: str,
) -> tuple[list[SDG], PaginationMeta]:
    statement = select(SDG)
    if search:
        search_text = search.strip()
        pattern = f"%{search_text}%"
        filters = [SDG.name.ilike(pattern), SDG.description.ilike(pattern)]
        if search_text.isdigit():
            filters.append(SDG.number == int(search_text))
        statement = statement.where(or_(*filters))
    if is_active is not None:
        statement = statement.where(SDG.is_active.is_(is_active))
    sort_columns = {
        "number": SDG.number,
        "name": SDG.name,
        "status": SDG.is_active,
        "created_at": SDG.created_at,
    }
    sort_column = sort_columns[sort_by]
    statement = statement.order_by(
        sort_column.desc() if sort_order == "desc" else sort_column.asc(),
        SDG.id,
    )
    return await paginate_statement(session, statement, pagination)
