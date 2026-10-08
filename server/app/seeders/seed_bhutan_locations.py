"""Seed the reviewed Dzongkhag -> Gewog -> Chiwog hierarchy atomically."""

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
from app.seeders.bhutan_dataset import read_dataset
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
]
PARENT_RULES = [("DZONGKHAG", "GEWOG"), ("GEWOG", "CHIWOG")]


def load_data() -> dict:
    return read_dataset().model_dump() | {
        "types": TYPE_DEFINITIONS,
        "parent_rules": PARENT_RULES,
    }


def normalized_name(name: str) -> str:
    return name.strip().casefold()


async def upsert_locations(
    session: AsyncSession,
    country: Country,
    records: list[LocationCreate],
    *,
    aliases: dict[str, list[str]] | None = None,
    resolved: dict[str, Location] | None = None,
) -> dict[str, int]:
    """Preserve IDs/edits; resolve seed codes first, then unambiguous sibling names.

    Caller owns the country lock and transaction. Prefetch once per level rather
    than querying every possible identity separately for every imported row.
    A moved coded row is a conflict, never permission to create a duplicate.
    """
    counts = {"created": 0, "updated": 0, "skipped": 0}
    existing_rows = list(
        (
            await session.scalars(
                select(Location).where(Location.country_id == country.id)
            )
        ).all()
    )
    by_code: dict[tuple[uuid.UUID, str], list[Location]] = {}
    by_name: dict[tuple[uuid.UUID, uuid.UUID | None, str], Location] = {}
    for row in existing_rows:
        if row.code:
            by_code.setdefault((row.location_type_id, row.code), []).append(row)
        by_name[(row.location_type_id, row.parent_id, normalized_name(row.name))] = row
    for data in records:
        if data.country_id != country.id:
            conflict("Seed record belongs to another country")
        coded = by_code.get((data.location_type_id, data.code), []) if data.code else []
        if len(coded) > 1:
            conflict(f"Ambiguous existing seed code: {data.code}")
        names = [data.name, *(aliases or {}).get(data.code or "", [])]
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
        if coded:
            candidates[coded[0].id] = coded[0]
        if len(candidates) > 1:
            conflict(
                f"Seed code/name resolves to different existing locations: {data.code or data.name}"
            )
        existing = next(iter(candidates.values()), None)
        if existing:
            if existing.parent_id != data.parent_id:
                conflict(
                    f"Existing seed location has a different parent: {data.code or data.name}"
                )
            await location_service.validate(session, existing, country)
            if data.code and existing.code is None:
                # Attach provenance identity to a pre-existing uncoded location.
                # Its UUID, name, activation and dependent records stay intact.
                existing.code = data.code
                by_code[(existing.location_type_id, data.code)] = [existing]
                counts["updated"] += 1
            else:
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
            if row.code:
                by_code[(row.location_type_id, row.code)] = [row]
            counts["created"] += 1
        if resolved is not None and data.code:
            resolved[data.code] = row
    await session.flush()
    return counts


async def seed(session: AsyncSession) -> dict:
    data = load_data()  # Reject invalid national totals, duplicates and orphans first.
    async with mutation(session):
        country_counts = await upsert_countries(session)
        country = await countries.get_by_iso2(session, data["country_iso2"])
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
        for key, type_code in (
            ("dzongkhags", "DZONGKHAG"),
            ("gewogs", "GEWOG"),
            ("chiwogs", "CHIWOG"),
        ):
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
                        code=r["code"],
                    )
                    for r in records
                ],
                aliases={r["code"]: r["aliases"] for r in records},
                resolved=resolved,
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
                    f"Existing Bhutan {key} conflict with the workbook; review extra or unmapped records"
                )
        return counts | {"normalization": normalization}


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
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
                            await seed(session),
                        )
                finally:
                    await transaction.rollback()
        else:
            async with factory() as session:
                print("Bhutan geography:", await seed(session))
    finally:
        await get_engine().dispose()


if __name__ == "__main__":
    asyncio.run(main())
