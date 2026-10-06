import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.locations.models import Country
from app.shared import PaginationParams, paginate_statement


async def get_by_id(
    session: AsyncSession, country_id: uuid.UUID, *, lock: bool = False
) -> Country | None:
    statement = (
        select(Country)
        .where(Country.id == country_id)
        .execution_options(populate_existing=True)
    )
    if lock:
        statement = statement.with_for_update()
    return await session.scalar(statement)


async def get_by_iso2(session: AsyncSession, iso2: str) -> Country | None:
    return await session.scalar(select(Country).where(Country.iso2 == iso2.upper()))


async def duplicate(
    session: AsyncSession, iso2: str, iso3: str, exclude_id: uuid.UUID | None = None
) -> bool:
    statement = select(Country.id).where(
        or_(Country.iso2 == iso2, Country.iso3 == iso3)
    )
    if exclude_id:
        statement = statement.where(Country.id != exclude_id)
    return await session.scalar(statement.limit(1)) is not None


async def list_filtered(
    session: AsyncSession,
    pagination: PaginationParams,
    *,
    search: str | None = None,
    is_active: bool | None = True,
    structured: bool | None = None,
    sort: str = "name",
):
    statement = select(Country)
    if is_active is not None:
        statement = statement.where(Country.is_active == is_active)
    if structured is not None:
        statement = statement.where(Country.structured_locations_enabled == structured)
    if search:
        statement = statement.where(
            func.lower(Country.name).contains(search.lower(), autoescape=True)
        )
    column = {
        "name": Country.name,
        "iso2": Country.iso2,
        "created_at": Country.created_at,
    }[sort.lstrip("-")]
    return await paginate_statement(
        session,
        statement.order_by(
            column.desc() if sort.startswith("-") else column.asc(), Country.id
        ),
        pagination,
    )
