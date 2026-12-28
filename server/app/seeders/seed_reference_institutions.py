"""Seed the reviewed Bhutan school and institution roster."""

import asyncio
import json
import uuid
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import close_database_connection, get_session_factory
from app.modules.audit.seeds import record_catalog_seed
from app.modules.locations.models import Country, Location, LocationType
from app.modules.organizations.models import Organization, OrganizationType
from app.seeders.seed_bhutan_locations import load_data, normalized_name

DATA_PATH = Path(__file__).with_name("data") / "reference_institutions.json"


async def seed(db: AsyncSession) -> int:
    roster = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    geography = load_data()
    async with db.begin():
        country_id = await db.scalar(
            select(Country.id)
            .where(Country.is_bhutan.is_(True), Country.is_active.is_(True))
            .with_for_update()
        )
        if country_id is None:
            raise ValueError("Seed the Bhutan geography before the institution roster.")

        locations = await db.execute(
            select(Location.id, Location.parent_id, Location.name, LocationType.code)
            .join(LocationType, LocationType.id == Location.location_type_id)
            .where(
                Location.country_id == country_id,
                Location.is_active.is_(True),
                LocationType.is_active.is_(True),
            )
        )
        by_name = {
            (kind, parent, normalized_name(name)): identifier
            for identifier, parent, name, kind in locations
        }
        by_code: dict[str, uuid.UUID] = {}
        for layer, kind in (
            ("dzongkhags", "DZONGKHAG"),
            ("gewogs", "GEWOG"),
            ("chiwogs", "CHIWOG"),
        ):
            for record in geography[layer]:
                parent = record.get("parent_code")
                if parent is not None and parent not in by_code:
                    continue
                matches = {
                    by_name[key]
                    for name in [record["name"], *record["aliases"]]
                    if (key := (kind, by_code.get(parent), normalized_name(name)))
                    in by_name
                }
                if len(matches) == 1:
                    by_code[record["code"]] = matches.pop()

        type_ids = {
            code: identifier
            for code, identifier in await db.execute(
                select(OrganizationType.code, OrganizationType.id).where(
                    OrganizationType.is_active.is_(True)
                )
            )
        }
        existing_names = set(
            await db.scalars(
                select(func.lower(func.btrim(Organization.name))).where(
                    Organization.country_id == country_id
                )
            )
        )
        records = []
        for row in roster:
            names = [row["name"], *row.get("aliases", [])]
            if row.get("review_required") or any(
                name.strip().lower() in existing_names for name in names
            ):
                continue
            location = by_code.get(row.get("location_code"))
            if location is None or row["type"] not in type_ids:
                raise ValueError(f"Missing seed geography or type for {row['name']}.")
            records.append(
                {
                    "id": uuid.uuid5(
                        uuid.NAMESPACE_URL, f"vmis:reference-institution:{row['name']}"
                    ),
                    "name": row["name"],
                    "organization_type_id": type_ids[row["type"]],
                    "address_country_id": country_id,
                    "address_location_id": location,
                }
            )
        if not records:
            return 0
        inserted = await db.scalars(
            insert(Organization)
            .values(records)
            .on_conflict_do_nothing()
            .returning(Organization.id)
        )
        created = len(inserted.all())
        await record_catalog_seed(db, {"organizations": created})
        return created


async def main() -> None:
    try:
        async with get_session_factory()() as db:
            print("Reference institutions created:", await seed(db))
    finally:
        await close_database_connection()


if __name__ == "__main__":
    asyncio.run(main())
