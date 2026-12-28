"""Insert missing reference countries."""

import asyncio
import json
from pathlib import Path

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_session_factory
from app.modules.locations.models import Country
from app.modules.locations.schemas.country import CountryCreate
from app.modules.locations.services.common import mutation
from app.modules.locations.services.evidence import record_import

DATA = Path(__file__).parent / "data"


async def upsert_countries(session: AsyncSession) -> dict[str, int]:
    # Validate the entire committed snapshot before issuing any writes.
    source = json.loads(DATA.joinpath("countries.json").read_text(encoding="utf-8"))
    rows = [
        (
            CountryCreate(
                name=row["name"],
                official_name=row.get("official_name"),
                structured_locations_enabled=row["iso2"] == "BT",
            ),
            row["iso2"] == "BT",
        )
        for row in source
    ]
    if len(rows) != 249 or len({row.name.casefold() for row, _ in rows}) != 249:
        raise ValueError("Country snapshot must contain 249 unique names")
    # Serialize reference imports so concurrent seed commands cannot insert duplicates.
    await session.execute(text("SELECT pg_advisory_xact_lock(190412, 1)"))
    existing = (await session.execute(select(Country.name, Country.is_bhutan))).all()
    names = {name.casefold() for name, is_bhutan in existing if not is_bhutan}
    has_bhutan = any(is_bhutan for _, is_bhutan in existing)
    created = 0
    for row, is_bhutan in rows:
        already_present = has_bhutan if is_bhutan else row.name.casefold() in names
        if already_present:
            continue
        session.add(Country(**row.model_dump(), is_bhutan=is_bhutan))
        created += 1
    await session.flush()
    return {"created": created, "updated": 0, "skipped": len(rows) - created}


async def seed(session: AsyncSession) -> dict[str, int]:
    async with mutation(session):
        counts = await upsert_countries(session)
        await record_import(session, {"countries_created": counts["created"]})
    return counts


async def main() -> None:
    async with get_session_factory()() as session:
        print("Countries:", await seed(session))


if __name__ == "__main__":
    asyncio.run(main())
