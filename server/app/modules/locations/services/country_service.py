import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.locations.models import Country
from app.modules.locations.repositories import country_repository as repo
from app.modules.locations.repositories.location_repository import active_exists
from app.modules.locations.schemas.country import CountryCreate, CountryUpdate
from app.modules.locations.services.common import (
    apply_changes,
    conflict,
    found,
    lock_country,
    mutation,
)


async def get(
    session: AsyncSession, country_id: uuid.UUID, *, active_only: bool = False
) -> Country:
    row = found(await repo.get_by_id(session, country_id), "Country")
    if active_only and not row.is_active:
        found(None, "Country")
    return row


async def create(session: AsyncSession, data: CountryCreate) -> Country:
    async with mutation(session):
        if await repo.duplicate(session, data.iso2, data.iso3):
            conflict("Country ISO code already exists")
        row = Country(**data.model_dump())
        session.add(row)
        await session.flush()
    return row


async def update(
    session: AsyncSession, country_id: uuid.UUID, data: CountryUpdate
) -> Country:
    async with mutation(session):
        row = await lock_country(session, country_id)
        if await repo.duplicate(
            session, data.iso2 or row.iso2, data.iso3 or row.iso3, row.id
        ):
            conflict("Country ISO code already exists")
        apply_changes(row, data)
        await session.flush()
    return row


async def set_active(
    session: AsyncSession, country_id: uuid.UUID, active: bool
) -> Country:
    async with mutation(session):
        row = await lock_country(session, country_id)
        if not active and await active_exists(session, country_id=country_id):
            conflict("Country has active locations; deactivate them first")
        row.is_active = active
        await session.flush()
    return row
