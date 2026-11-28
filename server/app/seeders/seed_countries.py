"""Insert missing ISO countries; preserve administrator-edited existing rows."""

import asyncio
import json
from pathlib import Path

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_session_factory
from app.modules.locations.models import Country
from app.modules.locations.schemas.country import CountryCreate
from app.modules.locations.services.common import mutation

DATA = Path(__file__).parent / "data"


async def upsert_countries(session: AsyncSession) -> dict[str, int]:
    # Validate the entire committed snapshot before issuing any writes.
    rows = [
        CountryCreate(**row, structured_locations_enabled=row["iso2"] == "BT")
        for row in json.loads(
            DATA.joinpath("countries.json").read_text(encoding="utf-8")
        )
    ]
    if (
        len(rows) != 249
        or len({r.iso2 for r in rows}) != 249
        or len({r.iso3 for r in rows}) != 249
    ):
        raise ValueError("Country snapshot must contain 249 unique ISO entries")
    created = 0
    for row in rows:
        inserted = await session.scalar(
            insert(Country)
            .values(**row.model_dump())
            .on_conflict_do_nothing(index_elements=[Country.iso2])
            .returning(Country.id)
        )
        if inserted:
            created += 1
    return {"created": created, "updated": 0, "skipped": len(rows) - created}


async def seed(session: AsyncSession) -> dict[str, int]:
    async with mutation(session):
        counts = await upsert_countries(session)
    return counts


async def main() -> None:
    async with get_session_factory()() as session:
        print("Countries:", await seed(session))


if __name__ == "__main__":
    asyncio.run(main())
