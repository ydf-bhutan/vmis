"""Audit evidence for country, location type, parent rule and location changes."""

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.services.capture import capture
from app.modules.audit.services.snapshots import changed_values
from app.modules.locations.models import Country, Location, LocationType

type GeographyRow = Country | LocationType | Location

GEOGRAPHY_SEED = "Geography seed"
GEOGRAPHY_IMPORT_ID = uuid.UUID(int=1)
ENTITY_TYPES: dict[type[GeographyRow], str] = {
    Country: "country",
    LocationType: "location_type",
    Location: "location",
}
FIELDS: dict[type[GeographyRow], tuple[str, ...]] = {
    Country: ("name", "official_name", "structured_locations_enabled", "is_active"),
    LocationType: (
        "name",
        "code",
        "category",
        "level_order",
        "is_required",
        "sort_order",
        "is_active",
    ),
    Location: ("name", "local_name", "sort_order", "is_active"),
}


async def describe(session: AsyncSession, row: GeographyRow) -> dict[str, Any]:
    """Read the auditable values, naming a location's type and parent."""
    state = {key: getattr(row, key) for key in FIELDS[type(row)]}
    if isinstance(row, Location):
        # Codes are unique within a country; type names are not.
        name, code = (
            await session.execute(
                select(LocationType.name, LocationType.code).where(
                    LocationType.id == row.location_type_id
                )
            )
        ).one()
        state["location_type"] = f"{name} ({code})"
        state["parent"] = (
            await session.scalar(
                select(Location.name).where(Location.id == row.parent_id)
            )
            if row.parent_id
            else None
        )
        for key in ("latitude", "longitude"):
            value = getattr(row, key)
            state[key] = None if value is None else float(value)
    return state


async def record_created(
    session: AsyncSession, row: GeographyRow, actor_id: uuid.UUID
) -> None:
    await _capture(session, row, actor_id, "CREATED", await describe(session, row))


async def record_changed(
    session: AsyncSession,
    row: GeographyRow,
    actor_id: uuid.UUID | None,
    action: str,
    before: dict[str, Any],
    *,
    deactivated_children: int = 0,
    system_name: str | None = None,
) -> None:
    """Stage an event only when a value, or an active child location, changed."""
    changes = changed_values(before, await describe(session, row))
    if deactivated_children:
        changes["child_locations_deactivated"] = deactivated_children
    if changes:
        await _capture(session, row, actor_id, action, changes, system_name=system_name)


async def record_moved(
    session: AsyncSession,
    row: Location,
    actor_id: uuid.UUID,
    before: dict[str, Any],
) -> None:
    """Record both parents even if they share a name."""
    after = await describe(session, row)
    await _capture(
        session,
        row,
        actor_id,
        "MOVED",
        {"before": {"parent": before["parent"]}, "after": {"parent": after["parent"]}},
    )


async def record_deleted(
    session: AsyncSession,
    row: GeographyRow,
    actor_id: uuid.UUID | None,
    *,
    reason_code: str | None = None,
    system_name: str | None = None,
) -> None:
    """Call before the delete, while the names can still be read."""
    before = await describe(session, row)
    # The references cannot be looked up later, so keep their IDs as well.
    for key in ("country_id", "location_type_id", "parent_id"):
        if value := getattr(row, key, None):
            before[key] = str(value)
    await _capture(
        session,
        row,
        actor_id,
        "DELETED",
        {"before": before, "after": None},
        reason_code=reason_code,
        system_name=system_name,
    )


async def _capture(
    session: AsyncSession,
    row: GeographyRow,
    actor_id: uuid.UUID | None,
    action: str,
    changes: dict[str, Any],
    *,
    reason_code: str | None = None,
    system_name: str | None = None,
) -> None:
    entity_type = ENTITY_TYPES[type(row)]
    await capture(
        session,
        actor_user_id=actor_id,
        action=f"{entity_type.upper()}_{action}",
        entity_type=entity_type,
        entity_id=row.id,
        changes=changes,
        reason_code=reason_code,
        system_name=system_name,
    )


async def record_parent_rule(
    session: AsyncSession,
    parent: LocationType,
    child: LocationType,
    actor_id: uuid.UUID | None,
    action: str,
    *,
    reason_code: str | None = None,
    system_name: str | None = None,
) -> None:
    """A parent rule has no ID of its own, so the event targets the child type."""
    await capture(
        session,
        actor_user_id=actor_id,
        action=f"LOCATION_PARENT_RULE_{action}",
        entity_type="location_type",
        entity_id=child.id,
        changes={"parent_type": parent.name, "child_type": child.name},
        reason_code=reason_code,
        system_name=system_name,
    )


async def record_import(session: AsyncSession, counts: dict[str, int]) -> None:
    """Summarize a reference import in one event; a run without changes adds none."""
    changes = {key: value for key, value in counts.items() if value}
    if changes:
        await capture(
            session,
            actor_user_id=None,
            action="REFERENCE_GEOGRAPHY_SEEDED",
            entity_type="geography_import",
            entity_id=GEOGRAPHY_IMPORT_ID,
            changes=changes,
            system_name=GEOGRAPHY_SEED,
        )
