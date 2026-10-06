"""Seed reviewed Bhutan configuration and source-backed geography transactionally."""

import asyncio
import json
import uuid
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_session_factory
from app.modules.locations.models import Location, LocationType, LocationTypeParentRule
from app.modules.locations.repositories import country_repository as countries
from app.modules.locations.repositories import location_repository as locations
from app.modules.locations.repositories import location_type_repository as types
from app.modules.locations.schemas.location import LocationCreate
from app.modules.locations.schemas.location_type import LocationTypeCreate
from app.modules.locations.services import location_service, location_type_service
from app.modules.locations.services.common import conflict, lock_country, mutation
from app.seeders.seed_countries import upsert_countries


def load_data() -> dict:
    data = json.loads(
        Path(__file__)
        .with_name("data")
        .joinpath("bhutan.json")
        .read_text(encoding="utf-8")
    )
    dzongkhags = data["dzongkhags"]
    if (
        len(dzongkhags) != 20
        or len({d["code"] for d in dzongkhags}) != 20
        or len({d["name"].strip().lower() for d in dzongkhags}) != 20
    ):
        raise ValueError("Bhutan dataset must contain exactly 20 unique Dzongkhags")
    gewogs = data["gewogs"]
    if data["gewog_dataset_complete"] and len(gewogs) != 205:
        raise ValueError("Complete Gewog dataset must contain 205 records")
    if gewogs and not data["gewog_dataset_complete"]:
        raise ValueError(
            "Partial Gewog data requires a separately named seed, not this national seed"
        )
    codes = {d["code"] for d in dzongkhags}
    keys = [(g["parent_code"], g["name"].strip().lower()) for g in gewogs]
    if len(set(keys)) != len(keys) or any(
        g["parent_code"] not in codes for g in gewogs
    ):
        raise ValueError("Duplicate or orphan Gewog in committed data")
    if data["villages"]:
        raise ValueError(
            "Village import requires a separately reviewed authoritative hierarchy dataset"
        )
    return data


async def upsert_locations(
    session: AsyncSession, country, records: list[LocationCreate]
) -> dict[str, int]:
    """Reusable insert-preserving upsert; caller owns country lock and transaction."""
    counts = {"created": 0, "updated": 0, "skipped": 0}
    for data in records:
        existing = (
            await session.scalar(
                select(Location).where(
                    Location.country_id == data.country_id,
                    Location.location_type_id == data.location_type_id,
                    Location.parent_id == data.parent_id,
                    Location.code == data.code,
                )
            )
            if data.code
            else None
        )
        if existing is None:
            existing = await session.scalar(
                select(Location).where(
                    Location.country_id == data.country_id,
                    Location.location_type_id == data.location_type_id,
                    Location.parent_id == data.parent_id,
                    Location.name == data.name,
                )
            )
        if existing:
            # Revalidate existing structure but preserve names, codes and activation.
            await location_service.validate(session, existing, country)
            counts["skipped"] += 1
            continue
        if await locations.duplicate(
            session, data.country_id, data.parent_id, data.location_type_id, data.name
        ):
            conflict("Seed conflicts with an existing administrator-created location")
        row = Location(id=uuid.uuid4(), **data.model_dump())
        await location_service.validate(session, row, country)
        session.add(row)
        await session.flush()
        counts["created"] += 1
    return counts


async def seed(session: AsyncSession) -> dict:
    data = load_data()
    async with mutation(session):
        country_counts = await upsert_countries(session)
        country = await countries.get_by_iso2(session, data["country_iso2"])
        if country is None:
            raise ValueError("Bhutan country record is missing")
        country = await lock_country(session, country.id)
        if not country.is_active:
            conflict("Bhutan is inactive; activate it deliberately before seeding")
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
                type_counts["skipped"] += 1
            configured[row.code] = row
        pairs = {(configured[p].id, configured[c].id) for p, c in data["parent_rules"]}
        existing_pairs = {
            (r.parent_type_id, r.child_type_id)
            for r in await types.rules(session, country.id)
        }
        if not (await types.edges(session, country.id)).issubset(
            pairs | existing_pairs
        ):
            conflict("Seed rules would invalidate existing geography")
        rule_counts = {"created": 0, "updated": 0, "skipped": 0}
        for parent_id, child_id in pairs:
            parent = await types.get_by_id(session, parent_id)
            child = await types.get_by_id(session, child_id)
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
        dzongkhag_counts = await upsert_locations(
            session,
            country,
            [
                LocationCreate(
                    country_id=country.id,
                    location_type_id=configured["DZONGKHAG"].id,
                    **d,
                )
                for d in data["dzongkhags"]
            ],
        )
        roots = list(
            (
                await session.scalars(
                    select(Location).where(
                        Location.country_id == country.id,
                        Location.location_type_id == configured["DZONGKHAG"].id,
                    )
                )
            ).all()
        )
        if len(roots) != 20 or any(r.parent_id is not None for r in roots):
            conflict(
                "Bhutan must have exactly 20 root Dzongkhags after this seed; review existing data"
            )
        roots_by_code = {r.code: r for r in roots}
        gewog_counts = await upsert_locations(
            session,
            country,
            [
                LocationCreate(
                    country_id=country.id,
                    location_type_id=configured["GEWOG"].id,
                    parent_id=roots_by_code[g["parent_code"]].id,
                    name=g["name"],
                    code=g.get("code"),
                )
                for g in data["gewogs"]
            ],
        )
        if data["gewog_dataset_complete"]:
            gewogs = list(
                (
                    await session.scalars(
                        select(Location).where(
                            Location.country_id == country.id,
                            Location.location_type_id == configured["GEWOG"].id,
                        )
                    )
                ).all()
            )
            if len(gewogs) != 205 or any(
                g.parent_id not in {r.id for r in roots} for g in gewogs
            ):
                conflict(
                    "Bhutan Gewog count or parent mapping conflicts with reviewed seed"
                )
        return {
            "countries": country_counts,
            "types": type_counts,
            "rules": rule_counts,
            "dzongkhags": dzongkhag_counts,
            "gewogs": gewog_counts,
        }


async def main() -> None:
    async with get_session_factory()() as session:
        print("Bhutan geography:", await seed(session))


if __name__ == "__main__":
    asyncio.run(main())
