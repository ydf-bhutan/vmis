import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.locations.bhutan import (
    BHUTAN_PARENT_RULES,
    BHUTAN_TYPE_CODES,
    HIERARCHY_MESSAGE,
    UNSUPPORTED_TYPE_MESSAGE,
)
from app.modules.locations.models import Location, LocationType, LocationTypeParentRule
from app.modules.locations.repositories import location_type_repository as repo
from app.modules.locations.repositories.location_repository import active_exists
from app.modules.locations.schemas.location_type import (
    LocationTypeCreate,
    LocationTypeUpdate,
    ParentRuleCreate,
)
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
    record_parent_rule,
)


async def get(session: AsyncSession, type_id: uuid.UUID) -> LocationType:
    return found(await repo.get_by_id(session, type_id), "Location type")


async def validate_edge(
    session: AsyncSession,
    parent: LocationType,
    child: LocationType,
    *,
    configured_rules: set[tuple[uuid.UUID, uuid.UUID]] | None = None,
) -> None:
    if parent.country_id != child.country_id:
        conflict("Parent and child types must belong to the same country")
    if parent.id == child.id or parent.level_order >= child.level_order:
        conflict("Parent type must have a lower level_order than child type")
    if configured_rules is None:
        configured_rules = {
            (r.parent_type_id, r.child_type_id)
            for r in await repo.rules(session, child.country_id)
        }
    if configured_rules and (parent.id, child.id) not in configured_rules:
        conflict(
            "Parent/child location types are not permitted by this country's rules"
        )


async def create(
    session: AsyncSession, data: LocationTypeCreate, *, actor_id: uuid.UUID
) -> LocationType:
    async with mutation(session):
        country = await lock_country(session, data.country_id)
        if country.is_bhutan and data.code not in BHUTAN_TYPE_CODES:
            conflict(UNSUPPORTED_TYPE_MESSAGE)
        if data.is_active and not country.is_active:
            conflict("Cannot create an active type in an inactive country")
        if await repo.get_by_code(session, data.country_id, data.code):
            conflict("Location type code already exists in this country")
        row = LocationType(**data.model_dump())
        session.add(row)
        await session.flush()
        await record_created(session, row, actor_id)
    return row


async def update(
    session: AsyncSession,
    type_id: uuid.UUID,
    data: LocationTypeUpdate,
    *,
    actor_id: uuid.UUID,
) -> LocationType:
    async with mutation(session):
        country_id = (await get(session, type_id)).country_id
        country = await lock_country(session, country_id)
        row = await get(session, type_id)
        if country.is_bhutan and (data.code or row.code) not in BHUTAN_TYPE_CODES:
            conflict(UNSUPPORTED_TYPE_MESSAGE)
        if data.code:
            duplicate = await repo.get_by_code(session, country_id, data.code)
            if duplicate and duplicate.id != row.id:
                conflict("Location type code already exists in this country")
        before = await describe(session, row)
        apply_changes(row, data)
        await session.flush()
        types = {
            t.id: t
            for t in await repo.for_country(session, country_id, active_only=False)
        }
        rules = await repo.rules(session, country_id)
        for parent_id, child_id in {
            (r.parent_type_id, r.child_type_id) for r in rules
        } | await repo.edges(session, country_id):
            if types[parent_id].level_order >= types[child_id].level_order:
                conflict(
                    "Updated level_order conflicts with existing rules or locations"
                )
        await record_changed(session, row, actor_id, "UPDATED", before)
    return row


async def set_active(
    session: AsyncSession, type_id: uuid.UUID, active: bool, *, actor_id: uuid.UUID
) -> LocationType:
    async with mutation(session):
        country = await lock_country(session, (await get(session, type_id)).country_id)
        row = await get(session, type_id)
        if active and not country.is_active:
            conflict("Country must be active before activating its type")
        if not active and await active_exists(session, type_id=type_id):
            conflict("Location type is in use by active locations")
        before = await describe(session, row)
        row.is_active = active
        await session.flush()
        await record_changed(session, row, actor_id, "STATUS_UPDATED", before)
    return row


async def create_rule(
    session: AsyncSession, data: ParentRuleCreate, *, actor_id: uuid.UUID
) -> LocationTypeParentRule:
    async with mutation(session):
        country = await lock_country(
            session, (await get(session, data.parent_type_id)).country_id
        )
        parent = await get(session, data.parent_type_id)
        child = await get(session, data.child_type_id)
        if not country.is_active or not parent.is_active or not child.is_active:
            conflict("Parent rules require an active country and active location types")
        if country.is_bhutan and (parent.code, child.code) not in BHUTAN_PARENT_RULES:
            conflict(HIERARCHY_MESSAGE)
        await validate_edge(session, parent, child, configured_rules=set())
        if await session.get(LocationTypeParentRule, (parent.id, child.id)):
            conflict("Parent rule already exists")
        existing = {
            (r.parent_type_id, r.child_type_id)
            for r in await repo.rules(session, parent.country_id)
        }
        proposed = existing | {(parent.id, child.id)}
        if not (await repo.edges(session, parent.country_id)).issubset(proposed):
            conflict(
                "Rules would invalidate existing location edges; configure rules before importing nodes"
            )
        if await session.scalar(
            select(Location.id)
            .where(Location.location_type_id == child.id, Location.parent_id.is_(None))
            .limit(1)
        ):
            conflict("Child type is already used by root locations")
        row = LocationTypeParentRule(**data.model_dump())
        session.add(row)
        await session.flush()
        await record_parent_rule(session, parent, child, actor_id, "CREATED")
    return row


async def remove_rule(
    session: AsyncSession,
    parent_id: uuid.UUID,
    child_id: uuid.UUID,
    *,
    actor_id: uuid.UUID,
) -> None:
    async with mutation(session):
        await lock_country(session, (await get(session, parent_id)).country_id)
        row = found(
            await session.get(LocationTypeParentRule, (parent_id, child_id)),
            "Parent rule",
        )
        parent, child = await get(session, parent_id), await get(session, child_id)
        if (parent_id, child_id) in await repo.edges(session, parent.country_id):
            conflict(
                "Parent rule is used by existing locations (including inactive records)"
            )
        await record_parent_rule(session, parent, child, actor_id, "DELETED")
        await session.delete(row)
