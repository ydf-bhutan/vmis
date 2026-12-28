import uuid

from sqlalchemy import func, literal, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.locations.models import Country, Location, LocationType
from app.shared import PaginationParams, paginate_statement

MAX_HIERARCHY_DEPTH = 64
MAX_TREE_NODES = 1000


def lookup_statement(*, active_only: bool = False):
    statement = (
        select(Location)
        .join(Country, Location.country_id == Country.id)
        .join(LocationType, Location.location_type_id == LocationType.id)
    )
    if active_only:
        statement = statement.where(
            Location.is_active.is_(True),
            Country.is_active.is_(True),
            LocationType.is_active.is_(True),
        )
    return statement


async def get_by_id(
    session: AsyncSession, location_id: uuid.UUID, *, active_only: bool = False
) -> Location | None:
    return await session.scalar(
        lookup_statement(active_only=active_only)
        .where(Location.id == location_id)
        .execution_options(populate_existing=True)
    )


async def list_filtered(
    session: AsyncSession,
    pagination: PaginationParams,
    *,
    country_id: uuid.UUID | None = None,
    location_type_id: uuid.UUID | None = None,
    type_code: str | None = None,
    parent_id: uuid.UUID | None = None,
    is_active: bool | None = True,
    search: str | None = None,
    root_only: bool = False,
    sort: str = "name",
):
    statement = lookup_statement(active_only=is_active is True)
    for column, value in [
        (Location.country_id, country_id),
        (Location.location_type_id, location_type_id),
        (Location.parent_id, parent_id),
        (Location.is_active, is_active),
    ]:
        if value is not None:
            statement = statement.where(column == value)
    if type_code:
        statement = statement.where(LocationType.code == type_code.upper())
    if root_only:
        statement = statement.where(Location.parent_id.is_(None))
    if search:
        statement = statement.where(
            func.lower(Location.name).contains(search.lower(), autoescape=True)
        )
    sort_column = {
        "name": Location.name,
        "sort_order": Location.sort_order,
        "created_at": Location.created_at,
    }[sort.lstrip("-")]
    return await paginate_statement(
        session,
        statement.order_by(
            sort_column.desc() if sort.startswith("-") else sort_column.asc(),
            Location.id,
        ),
        pagination,
    )


async def duplicate(
    session: AsyncSession,
    country_id: uuid.UUID,
    parent_id: uuid.UUID | None,
    type_id: uuid.UUID,
    name: str,
    exclude_id: uuid.UUID | None = None,
) -> bool:
    statement = select(Location.id).where(
        Location.country_id == country_id,
        Location.parent_id == parent_id,
        Location.location_type_id == type_id,
        func.lower(func.btrim(Location.name)) == name.strip().lower(),
    )
    if exclude_id:
        statement = statement.where(Location.id != exclude_id)
    return await session.scalar(statement.limit(1)) is not None


async def active_exists(
    session: AsyncSession,
    *,
    country_id: uuid.UUID | None = None,
    type_id: uuid.UUID | None = None,
    parent_id: uuid.UUID | None = None,
) -> bool:
    statement = select(Location.id).where(Location.is_active.is_(True))
    for column, value in [
        (Location.country_id, country_id),
        (Location.location_type_id, type_id),
        (Location.parent_id, parent_id),
    ]:
        if value is not None:
            statement = statement.where(column == value)
    return await session.scalar(statement.limit(1)) is not None


def hierarchy_cte(
    location_id: uuid.UUID | set[uuid.UUID],
    *,
    ancestors: bool = False,
    max_depth: int = MAX_HIERARCHY_DEPTH,
):
    table = Location.__table__
    roots = location_id if isinstance(location_id, set) else {location_id}
    cte = (
        select(table.c.id, table.c.parent_id, literal(0).label("depth"))
        .where(table.c.id.in_(roots))
        .cte("location_hierarchy", recursive=True)
    )
    join = table.c.id == cte.c.parent_id if ancestors else table.c.parent_id == cte.c.id
    return cte.union_all(
        select(table.c.id, table.c.parent_id, (cte.c.depth + 1).label("depth"))
        .join(cte, join)
        .where(cte.c.depth < max_depth)
    )


async def ancestors(session: AsyncSession, location_id: uuid.UUID) -> list[Location]:
    cte = hierarchy_cte(location_id, ancestors=True)
    return list(
        (
            await session.scalars(
                select(Location)
                .join(cte, Location.id == cte.c.id)
                .order_by(cte.c.depth.desc())
            )
        ).all()
    )


async def subtree_height(session: AsyncSession, location_id: uuid.UUID) -> int:
    cte = hierarchy_cte(location_id)
    return await session.scalar(select(func.max(cte.c.depth))) or 0


async def child_type_ids(
    session: AsyncSession, location_id: uuid.UUID
) -> set[uuid.UUID]:
    return set(
        (
            await session.scalars(
                select(Location.location_type_id)
                .where(Location.parent_id == location_id)
                .distinct()
            )
        ).all()
    )


async def cascade_deactivate(session: AsyncSession, location_id: uuid.UUID) -> int:
    """Deactivate the branch and return how many active descendants it held."""
    cte = hierarchy_cte(location_id)
    changed = await session.scalars(
        update(Location)
        .where(Location.id.in_(select(cte.c.id)), Location.is_active.is_(True))
        .values(is_active=False, updated_at=func.now())
        .returning(Location.id)
        .execution_options(synchronize_session=False)
    )
    return sum(identifier != location_id for identifier in changed)


async def tree_roots(
    session: AsyncSession,
    country_id: uuid.UUID,
    *,
    root_id: uuid.UUID | None,
    active_only: bool,
) -> list[Location]:
    statement = lookup_statement(active_only=active_only).where(
        Location.country_id == country_id
    )
    statement = (
        statement.where(Location.id == root_id)
        if root_id
        else statement.where(Location.parent_id.is_(None))
    )
    return list(
        (
            await session.scalars(
                statement.order_by(
                    Location.sort_order, Location.name, Location.id
                ).limit(MAX_TREE_NODES + 1)
            )
        ).all()
    )


async def frontier_children(
    session: AsyncSession, ids: list[uuid.UUID], *, active_only: bool, limit: int
) -> list[Location]:
    statement = (
        lookup_statement(active_only=active_only)
        .where(Location.parent_id.in_(ids))
        .order_by(Location.sort_order, Location.name, Location.id)
        .limit(limit)
    )
    return list((await session.scalars(statement)).all())
