import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.locations.bhutan import (
    BHUTAN_PARENT_RULES,
    BHUTAN_TYPE_CODES,
    HIERARCHY_MESSAGE,
    UNSUPPORTED_TYPE_MESSAGE,
)
from app.modules.locations.models import Country, Location
from app.modules.locations.repositories import location_repository as repo
from app.modules.locations.repositories import location_type_repository as types
from app.modules.locations.schemas.country import CountryResponse
from app.modules.locations.schemas.location import (
    LocationCreate,
    LocationMove,
    LocationPathResponse,
    LocationSummary,
    LocationTreeNode,
    LocationUpdate,
)
from app.modules.locations.services import country_service, location_type_service
from app.modules.locations.services.common import (
    apply_changes,
    conflict,
    found,
    lock_country,
    mutation,
)
from app.modules.locations.services.evidence import (
    describe,
    record_changed,
    record_created,
    record_moved,
)


async def get(
    session: AsyncSession, location_id: uuid.UUID, *, active_only: bool = False
) -> Location:
    return found(
        await repo.get_by_id(session, location_id, active_only=active_only), "Location"
    )


async def validate(
    session: AsyncSession, row: Location, country: Country, *, moving: bool = False
) -> None:
    location_type = await location_type_service.get(session, row.location_type_id)
    if location_type.country_id != row.country_id:
        conflict("Location type belongs to another country")
    if country.is_bhutan:
        if location_type.code not in BHUTAN_TYPE_CODES:
            conflict(UNSUPPORTED_TYPE_MESSAGE)
        if row.parent_id is None and location_type.code != "DZONGKHAG":
            conflict("Only Dzongkhags can be Bhutan root locations")
    if row.is_active and (not country.is_active or not location_type.is_active):
        conflict("Active locations require an active country and type")
    rules = {
        (r.parent_type_id, r.child_type_id)
        for r in await types.rules(session, row.country_id)
    }
    if row.parent_id is not None:
        if row.parent_id == row.id:
            conflict("Location cannot be its own parent")
        parent = await get(session, row.parent_id)
        if parent.country_id != row.country_id:
            conflict("Parent location belongs to another country")
        if row.is_active and not parent.is_active:
            conflict("Active locations require an active parent")
        path = await repo.ancestors(session, parent.id)
        if any(node.id == row.id for node in path):
            conflict("Move would create a cycle below a descendant")
        if not path or path[0].parent_id is not None:
            conflict("Existing hierarchy is cyclic or exceeds the maximum depth")
        height = await repo.subtree_height(session, row.id) if moving else 0
        if len(path) + height >= repo.MAX_HIERARCHY_DEPTH:
            conflict("Hierarchy exceeds the maximum of 64 nodes per path")
        parent_type = await location_type_service.get(session, parent.location_type_id)
        if (
            country.is_bhutan
            and (parent_type.code, location_type.code) not in BHUTAN_PARENT_RULES
        ):
            conflict(HIERARCHY_MESSAGE)
        await location_type_service.validate_edge(
            session, parent_type, location_type, configured_rules=rules
        )
    elif any(child_id == location_type.id for _, child_id in rules):
        conflict("This location type requires a configured parent")
    if await repo.duplicate(
        session, row.country_id, row.parent_id, row.location_type_id, row.name, row.id
    ):
        conflict("A location with this name, type, country and parent already exists")
    for child_type_id in await repo.child_type_ids(session, row.id):
        child_type = await location_type_service.get(session, child_type_id)
        await location_type_service.validate_edge(
            session, location_type, child_type, configured_rules=rules
        )


async def create(
    session: AsyncSession, data: LocationCreate, *, actor_id: uuid.UUID
) -> Location:
    async with mutation(session):
        country = await lock_country(session, data.country_id)
        row = Location(id=uuid.uuid4(), **data.model_dump())
        await validate(session, row, country)
        session.add(row)
        await session.flush()
        await record_created(session, row, actor_id)
    return row


async def update(
    session: AsyncSession,
    location_id: uuid.UUID,
    data: LocationUpdate,
    *,
    actor_id: uuid.UUID,
) -> Location:
    async with mutation(session):
        country = await lock_country(
            session, (await get(session, location_id)).country_id
        )
        row = await get(session, location_id)
        before = await describe(session, row)
        apply_changes(row, data)
        # Do not autoflush an unvalidated proposed hierarchy.
        with session.no_autoflush:
            await validate(session, row, country)
        await session.flush()
        await record_changed(session, row, actor_id, "UPDATED", before)
    return row


async def move(
    session: AsyncSession,
    location_id: uuid.UUID,
    data: LocationMove,
    *,
    actor_id: uuid.UUID,
) -> Location:
    async with mutation(session):
        country = await lock_country(
            session, (await get(session, location_id)).country_id
        )
        row = await get(session, location_id)
        before, previous_parent_id = await describe(session, row), row.parent_id
        row.parent_id = data.parent_id
        with session.no_autoflush:
            await validate(session, row, country, moving=True)
        await session.flush()
        if row.parent_id != previous_parent_id:
            await record_moved(session, row, actor_id, before)
    return row


async def set_active(
    session: AsyncSession,
    location_id: uuid.UUID,
    active: bool,
    *,
    actor_id: uuid.UUID,
    cascade: bool = False,
) -> Location:
    async with mutation(session):
        country = await lock_country(
            session, (await get(session, location_id)).country_id
        )
        row = await get(session, location_id)
        before, deactivated = await describe(session, row), 0
        if not active:
            if cascade:
                deactivated = await repo.cascade_deactivate(session, location_id)
            elif await repo.active_exists(session, parent_id=location_id):
                conflict(
                    "Active child locations exist; use cascade=true or deactivate them first"
                )
        row.is_active = active
        if active:
            with session.no_autoflush:
                await validate(session, row, country)
        await session.flush()
        await record_changed(
            session,
            row,
            actor_id,
            "STATUS_UPDATED",
            before,
            deactivated_children=deactivated,
        )
    return row


async def path(
    session: AsyncSession, location_id: uuid.UUID, *, active_only: bool = True
) -> LocationPathResponse:
    row = await get(session, location_id, active_only=active_only)
    country = await country_service.get(
        session, row.country_id, active_only=active_only
    )
    nodes = await repo.ancestors(session, row.id)
    if not nodes or nodes[0].parent_id is not None:
        conflict("Existing hierarchy is cyclic or exceeds the maximum depth")
    if active_only and any(not n.is_active for n in nodes):
        found(None, "Location")
    return LocationPathResponse(
        country=CountryResponse.model_validate(country),
        locations=[LocationSummary.model_validate(n) for n in nodes],
    )


async def bounded_nodes(
    session: AsyncSession,
    country_id: uuid.UUID,
    *,
    root_id: uuid.UUID | None = None,
    max_depth: int = 3,
    include_inactive: bool = False,
) -> list[Location]:
    await country_service.get(session, country_id, active_only=not include_inactive)
    if root_id:
        root = await get(session, root_id, active_only=not include_inactive)
        if root.country_id != country_id:
            conflict("Root belongs to another country")
    if not 1 <= max_depth <= 10:
        conflict("max_depth must be between 1 and 10")
    frontier = await repo.tree_roots(
        session, country_id, root_id=root_id, active_only=not include_inactive
    )
    nodes = list(frontier)
    for _ in range(max_depth):
        if len(nodes) > repo.MAX_TREE_NODES:
            conflict("Tree exceeds 1000 nodes; reduce depth or select a narrower root")
        if not frontier:
            break
        frontier = await repo.frontier_children(
            session,
            [n.id for n in frontier],
            active_only=not include_inactive,
            limit=repo.MAX_TREE_NODES + 1 - len(nodes),
        )
        nodes.extend(frontier)
    if len(nodes) > repo.MAX_TREE_NODES:
        conflict("Tree exceeds 1000 nodes; reduce depth or select a narrower root")
    return nodes


async def tree(
    session: AsyncSession, country_id: uuid.UUID, **kwargs
) -> list[LocationTreeNode]:
    nodes = await bounded_nodes(session, country_id, **kwargs)
    by_id = {
        n.id: LocationTreeNode(**LocationSummary.model_validate(n).model_dump())
        for n in nodes
    }
    roots = []
    for node in by_id.values():
        if node.parent_id in by_id:
            by_id[node.parent_id].children.append(node)
        else:
            roots.append(node)
    return roots
