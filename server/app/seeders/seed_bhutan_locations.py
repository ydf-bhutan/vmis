"""Seed the reviewed Bhutan hierarchy atomically.

Rural: Dzongkhag -> Gewog -> Chiwog. Urban: Dzongkhag -> Thromde -> Demkhong.
"""

import argparse
import asyncio
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_engine, get_session_factory
from app.modules.locations.models import (
    Country,
    Location,
    LocationType,
    LocationTypeParentRule,
)
from app.modules.locations.repositories import country_repository as countries
from app.modules.locations.repositories import location_type_repository as types
from app.modules.locations.schemas.location import LocationCreate
from app.modules.locations.schemas.location_type import LocationTypeCreate
from app.modules.locations.services import location_service, location_type_service
from app.modules.locations.services.common import conflict, lock_country, mutation
from app.modules.locations.services.evidence import (
    GEOGRAPHY_SEED,
    describe,
    record_changed,
    record_import,
)
from app.seeders.bhutan_dataset import read_dataset, read_urban_dataset
from app.seeders.normalize_bhutan_hierarchy import normalize
from app.seeders.seed_countries import upsert_countries

TYPE_DEFINITIONS = [
    {
        "code": "DZONGKHAG",
        "name": "Dzongkhag",
        "category": "ADMINISTRATIVE",
        "level_order": 10,
        "is_required": True,
    },
    {
        "code": "GEWOG",
        "name": "Gewog",
        "category": "ADMINISTRATIVE",
        "level_order": 20,
        "is_required": False,
    },
    {
        "code": "CHIWOG",
        "name": "Chiwog",
        "category": "ELECTORAL",
        "level_order": 30,
        "is_required": False,
    },
    # Urban counterparts share the Gewog/Chiwog levels under a Dzongkhag.
    {
        "code": "THROMDE",
        "name": "Thromde",
        "category": "ADMINISTRATIVE",
        "level_order": 20,
        "is_required": False,
        "sort_order": 1,
    },
    {
        "code": "DEMKHONG",
        "name": "Demkhong",
        "category": "ELECTORAL",
        "level_order": 30,
        "is_required": False,
        "sort_order": 1,
    },
]
PARENT_RULES = [
    ("DZONGKHAG", "GEWOG"),
    ("GEWOG", "CHIWOG"),
    ("DZONGKHAG", "THROMDE"),
    ("THROMDE", "DEMKHONG"),
]
LEVELS = (
    ("dzongkhags", "DZONGKHAG"),
    ("gewogs", "GEWOG"),
    ("chiwogs", "CHIWOG"),
    ("thromdes", "THROMDE"),
    ("demkhongs", "DEMKHONG"),
)


def load_data() -> dict:
    rural = read_dataset()
    urban = read_urban_dataset(rural)
    return (
        rural.model_dump()
        | urban.model_dump(include={"thromdes", "demkhongs"})
        | {"types": TYPE_DEFINITIONS, "parent_rules": PARENT_RULES}
    )


def normalized_name(name: str) -> str:
    return name.strip().casefold()


async def upsert_locations(
    session: AsyncSession,
    country: Country,
    records: list[LocationCreate],
    *,
    seed_codes: list[str] | None = None,
    aliases: dict[str, list[str]] | None = None,
    resolved: dict[str, Location] | None = None,
    apply_reference_names: bool = False,
) -> dict[str, int]:
    """Match imported locations by name within their type and parent.

    Caller owns the country lock and transaction. Prefetch once per level rather
    than querying separately for every imported row. Source codes only link rows
    within the workbook; they are never stored on locations.
    """
    if seed_codes is not None and len(seed_codes) != len(records):
        raise ValueError("Every seed location needs a matching source key")
    counts = {"created": 0, "updated": 0, "skipped": 0}
    existing_rows = list(
        (
            await session.scalars(
                select(Location).where(Location.country_id == country.id)
            )
        ).all()
    )
    by_name: dict[tuple[uuid.UUID, uuid.UUID | None, str], Location] = {}
    for row in existing_rows:
        by_name[(row.location_type_id, row.parent_id, normalized_name(row.name))] = row
    for index, data in enumerate(records):
        if data.country_id != country.id:
            conflict("Seed record belongs to another country")
        source_key = seed_codes[index] if seed_codes is not None else data.name
        names = [data.name, *(aliases or {}).get(source_key, [])]
        candidates = {
            candidate.id: candidate
            for name in names
            if (
                candidate := by_name.get(
                    (data.location_type_id, data.parent_id, normalized_name(name))
                )
            )
            is not None
        }
        if len(candidates) > 1:
            conflict(f"Seed names resolve to different existing locations: {data.name}")
        existing = next(iter(candidates.values()), None)
        if existing:
            if apply_reference_names and existing.name != data.name:
                del by_name[
                    (
                        data.location_type_id,
                        data.parent_id,
                        normalized_name(existing.name),
                    )
                ]
                before = await describe(session, existing)
                existing.name = data.name
                with session.no_autoflush:
                    await location_service.validate(session, existing, country)
                await record_changed(
                    session,
                    existing,
                    None,
                    "UPDATED",
                    before,
                    system_name=GEOGRAPHY_SEED,
                )
                by_name[
                    (data.location_type_id, data.parent_id, normalized_name(data.name))
                ] = existing
                counts["updated"] += 1
            else:
                await location_service.validate(session, existing, country)
                counts["skipped"] += 1
            row = existing
        else:
            row = Location(id=uuid.uuid4(), **data.model_dump())
            await location_service.validate(session, row, country)
            session.add(row)
            await session.flush()
            by_name[
                (row.location_type_id, row.parent_id, normalized_name(row.name))
            ] = row
            counts["created"] += 1
        if resolved is not None:
            resolved[source_key] = row
    await session.flush()
    return counts


async def seed(session: AsyncSession, *, apply_reference_names: bool = False) -> dict:
    data = load_data()  # Reject invalid national totals, duplicates and orphans first.
    async with mutation(session):
        country_counts = await upsert_countries(session)
        country = await countries.get_bhutan(session)
        if country is None:
            raise ValueError("Bhutan country record is missing")
        country = await lock_country(session, country.id)
        if not country.is_active or not country.structured_locations_enabled:
            conflict(
                "Bhutan must be active with structured locations enabled before seeding"
            )
        normalization = await normalize(session, country)
        configured = {}
        type_counts = {"created": 0, "updated": 0, "skipped": 0}
        for item in data["types"]:
            schema = LocationTypeCreate(country_id=country.id, **item)
            row = await types.get_by_code(session, country.id, schema.code)
            if row is None:
                row = LocationType(**schema.model_dump())
                session.add(row)
                await session.flush()
                type_counts["created"] += 1
            else:
                if not row.is_active:
                    conflict(
                        f"Activate the {row.code} location type deliberately before seeding"
                    )
                type_counts["skipped"] += 1
            configured[row.code] = row
        pairs = {(configured[p].id, configured[c].id) for p, c in data["parent_rules"]}
        existing_pairs = {
            (r.parent_type_id, r.child_type_id)
            for r in await types.rules(session, country.id)
        }
        # Add rural rules without invalidating existing administrator configuration.
        if not (await types.edges(session, country.id)).issubset(
            pairs | existing_pairs
        ):
            conflict("Seed rules would invalidate existing geography")
        rule_counts = {"created": 0, "updated": 0, "skipped": 0}
        for parent_id, child_id in pairs:
            parent, child = (
                await types.get_by_id(session, parent_id),
                await types.get_by_id(session, child_id),
            )
            assert parent is not None and child is not None
            await location_type_service.validate_edge(
                session, parent, child, configured_rules=set()
            )
            if await session.scalar(
                select(Location.id)
                .where(
                    Location.location_type_id == child_id, Location.parent_id.is_(None)
                )
                .limit(1)
            ):
                conflict("Seed rule child type is already used by root locations")
            if (parent_id, child_id) in existing_pairs:
                rule_counts["skipped"] += 1
            else:
                session.add(
                    LocationTypeParentRule(
                        parent_type_id=parent_id, child_type_id=child_id
                    )
                )
                rule_counts["created"] += 1
        await session.flush()
        counts = {
            "countries": country_counts,
            "types": type_counts,
            "rules": rule_counts,
        }
        resolved: dict[str, Location] = {}
        for key, type_code in LEVELS:
            records = data[key]
            counts[key] = await upsert_locations(
                session,
                country,
                [
                    LocationCreate(
                        country_id=country.id,
                        location_type_id=configured[type_code].id,
                        parent_id=resolved[r["parent_code"]].id
                        if "parent_code" in r
                        else None,
                        name=r["name"],
                    )
                    for r in records
                ],
                seed_codes=[r["code"] for r in records],
                aliases={r["code"]: r["aliases"] for r in records},
                resolved=resolved,
                apply_reference_names=apply_reference_names,
            )
            rows = list(
                (
                    await session.scalars(
                        select(Location).where(
                            Location.country_id == country.id,
                            Location.location_type_id == configured[type_code].id,
                        )
                    )
                ).all()
            )
            if {r.id for r in rows} != {resolved[r["code"]].id for r in records}:
                conflict(
                    f"Existing Bhutan {key} conflict with the seed snapshot; review extra or unmapped records"
                )
        await record_import(
            session,
            {
                "countries_created": country_counts["created"],
                "types_created": type_counts["created"],
                "rules_created": rule_counts["created"],
                "locations_created": sum(counts[key]["created"] for key, _ in LEVELS),
                "locations_updated": sum(counts[key]["updated"] for key, _ in LEVELS),
                **normalization,
            },
        )
        return counts | {"normalization": normalization}


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--apply-reference-names",
        action="store_true",
        help="Rename unambiguously matched locations to the bundled English spelling",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate against the configured database, then roll back every write",
    )
    args = parser.parse_args()
    factory = get_session_factory()  # Register all ORM models, including dependent FKs.
    try:
        if args.dry_run:
            async with get_engine().connect() as connection:
                transaction = await connection.begin()
                try:
                    async with AsyncSession(
                        bind=connection,
                        expire_on_commit=False,
                        join_transaction_mode="create_savepoint",
                    ) as session:
                        print(
                            "Bhutan geography (dry run, no changes saved):",
                            await seed(
                                session,
                                apply_reference_names=args.apply_reference_names,
                            ),
                        )
                finally:
                    await transaction.rollback()
        else:
            async with factory() as session:
                print(
                    "Bhutan geography:",
                    await seed(
                        session, apply_reference_names=args.apply_reference_names
                    ),
                )
    finally:
        await get_engine().dispose()


if __name__ == "__main__":
    asyncio.run(main())
