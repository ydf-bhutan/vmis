import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.modules.locations.models import (
    Country,
    Location,
    LocationType,
    LocationTypeParentRule,
)
from app.shared import PaginationParams, paginate_statement


async def get_by_id(session: AsyncSession, type_id: uuid.UUID) -> LocationType | None:
    return await session.scalar(
        select(LocationType)
        .where(LocationType.id == type_id)
        .execution_options(populate_existing=True)
    )


async def get_by_code(
    session: AsyncSession, country_id: uuid.UUID, code: str
) -> LocationType | None:
    return await session.scalar(
        select(LocationType).where(
            LocationType.country_id == country_id, LocationType.code == code.upper()
        )
    )


async def list_filtered(
    session: AsyncSession,
    pagination: PaginationParams,
    *,
    country_id: uuid.UUID | None = None,
    category: str | None = None,
    level_order: int | None = None,
    is_active: bool | None = True,
    search: str | None = None,
    sort: str | None = None,
):
    statement = select(LocationType).join(Country)
    if is_active is True:
        statement = statement.where(Country.is_active.is_(True))
    for column, value in [
        (LocationType.country_id, country_id),
        (LocationType.category, category),
        (LocationType.level_order, level_order),
        (LocationType.is_active, is_active),
    ]:
        if value is not None:
            statement = statement.where(column == value)
    if search:
        statement = statement.where(
            func.lower(LocationType.name).contains(search.lower(), autoescape=True)
        )
    return await paginate_statement(
        session,
        statement.order_by(
            *(
                (
                    LocationType.name.desc()
                    if sort == "-name"
                    else LocationType.name.asc(),
                    LocationType.id,
                )
                if sort
                else (
                    LocationType.level_order,
                    LocationType.sort_order,
                    LocationType.name,
                    LocationType.id,
                )
            )
        ),
        pagination,
    )


async def for_country(
    session: AsyncSession, country_id: uuid.UUID, *, active_only: bool = True
) -> list[LocationType]:
    statement = select(LocationType).where(LocationType.country_id == country_id)
    if active_only:
        statement = statement.where(LocationType.is_active.is_(True))
    return list(
        (
            await session.scalars(
                statement.order_by(
                    LocationType.level_order, LocationType.sort_order, LocationType.name
                )
            )
        ).all()
    )


async def rules(
    session: AsyncSession, country_id: uuid.UUID, *, active_only: bool = False
) -> list[LocationTypeParentRule]:
    parent = aliased(LocationType)
    child = aliased(LocationType)
    statement = (
        select(LocationTypeParentRule)
        .join(parent, parent.id == LocationTypeParentRule.parent_type_id)
        .join(child, child.id == LocationTypeParentRule.child_type_id)
        .where(parent.country_id == country_id)
    )
    if active_only:
        statement = statement.where(
            parent.is_active.is_(True), child.is_active.is_(True)
        )
    return list(
        (
            await session.scalars(
                statement.order_by(parent.level_order, parent.code, child.code)
            )
        ).all()
    )


async def edges(
    session: AsyncSession, country_id: uuid.UUID
) -> set[tuple[uuid.UUID, uuid.UUID]]:
    parent = aliased(Location)
    rows = await session.execute(
        select(parent.location_type_id, Location.location_type_id)
        .join(parent, Location.parent_id == parent.id)
        .where(Location.country_id == country_id)
        .distinct()
    )
    return {(parent_id, child_id) for parent_id, child_id in rows.all()}
