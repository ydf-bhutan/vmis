"""Remove unused obsolete Bhutan branches, inside the seed's country transaction."""

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.locations.bhutan import BHUTAN_PARENT_RULES, BHUTAN_TYPE_CODES
from app.modules.locations.models import (
    Country,
    Location,
    LocationType,
    LocationTypeParentRule,
)
from app.modules.locations.services.common import conflict
from app.modules.locations.services.deletion import require_unreferenced
from app.modules.locations.services.evidence import (
    GEOGRAPHY_SEED,
    record_deleted,
    record_parent_rule,
)

# Village nodes from early imports are never reinterpreted as Chiwogs. Thromdes are
# supported again and are matched by the seeder rather than removed here.
OBSOLETE_TYPES = {"VILLAGE"}
NORMALIZATION = "BHUTAN_HIERARCHY_NORMALIZED"


async def normalize(session: AsyncSession, country: Country) -> dict[str, int]:
    counts = {"locations_deleted": 0, "rules_deleted": 0, "types_deleted": 0}
    types = list(
        (
            await session.scalars(
                select(LocationType).where(LocationType.country_id == country.id)
            )
        ).all()
    )
    by_id = {t.id: t for t in types}
    obsolete = [t for t in types if t.code in OBSOLETE_TYPES]
    if any(t.code not in BHUTAN_TYPE_CODES | OBSOLETE_TYPES for t in types):
        conflict(
            "Unsupported Bhutan type exists; review it before normalizing the hierarchy"
        )
    # Deepest obsolete leaves first; referenced nodes cause the entire seed to roll back.
    rows = list(
        (
            await session.scalars(
                select(Location)
                .where(
                    Location.country_id == country.id,
                    Location.location_type_id.in_([t.id for t in obsolete]),
                )
                .with_for_update()
            )
        ).all()
    )
    remaining = {r.id: r for r in rows}
    while remaining:
        leaves = [
            r
            for r in remaining.values()
            if not any(child.parent_id == r.id for child in remaining.values())
        ]
        if not leaves:
            conflict(
                "Obsolete Bhutan branch contains a cycle; repair it before normalization"
            )
        for row in leaves:
            await require_unreferenced(session, row)
            await record_deleted(
                session,
                row,
                None,
                reason_code=NORMALIZATION,
                system_name=GEOGRAPHY_SEED,
            )
            await session.delete(row)
            await session.flush()
            del remaining[row.id]
            counts["locations_deleted"] += 1
    rules = list(
        (
            await session.scalars(
                select(LocationTypeParentRule).where(
                    or_(
                        LocationTypeParentRule.parent_type_id.in_(by_id),
                        LocationTypeParentRule.child_type_id.in_(by_id),
                    )
                )
            )
        ).all()
    )
    for rule in rules:
        if rule.parent_type_id not in by_id or rule.child_type_id not in by_id:
            conflict(
                "Cross-country Bhutan parent rule exists; repair it before normalization"
            )
        if (
            by_id[rule.parent_type_id].code,
            by_id[rule.child_type_id].code,
        ) in BHUTAN_PARENT_RULES:
            continue
        parent_locations = select(Location.id).where(
            Location.location_type_id == rule.parent_type_id
        )
        if await session.scalar(
            select(Location.id)
            .where(
                Location.location_type_id == rule.child_type_id,
                Location.parent_id.in_(parent_locations),
            )
            .limit(1)
        ):
            conflict(
                "An unsupported Bhutan parent rule is in use; move its locations before normalization"
            )
        await record_parent_rule(
            session,
            by_id[rule.parent_type_id],
            by_id[rule.child_type_id],
            None,
            "DELETED",
            reason_code=NORMALIZATION,
            system_name=GEOGRAPHY_SEED,
        )
        await session.delete(rule)
        counts["rules_deleted"] += 1
    await session.flush()
    for type_row in obsolete:
        await require_unreferenced(session, type_row)
        await record_deleted(
            session,
            type_row,
            None,
            reason_code=NORMALIZATION,
            system_name=GEOGRAPHY_SEED,
        )
        await session.delete(type_row)
        counts["types_deleted"] += 1
    await session.flush()
    return counts
