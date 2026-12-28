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
from app.modules.locations.services.evidence import (
    describe,
    record_changed,
    record_created,
)


async def get(
    session: AsyncSession, country_id: uuid.UUID, *, active_only: bool = False
) -> Country:
    row = found(await repo.get_by_id(session, country_id), "Country")
    if active_only and not row.is_active:
        found(None, "Country")
    return row


async def create(
    session: AsyncSession, data: CountryCreate, *, actor_id: uuid.UUID
) -> Country:
    async with mutation(session):
        row = Country(**data.model_dump())
        session.add(row)
        await session.flush()
        await record_created(session, row, actor_id)
    return row


async def update(
    session: AsyncSession,
    country_id: uuid.UUID,
    data: CountryUpdate,
    *,
    actor_id: uuid.UUID,
) -> Country:
    async with mutation(session):
        row = await lock_country(session, country_id)
        before = await describe(session, row)
        apply_changes(row, data)
        await session.flush()
        await record_changed(session, row, actor_id, "UPDATED", before)
    return row


async def set_active(
    session: AsyncSession, country_id: uuid.UUID, active: bool, *, actor_id: uuid.UUID
) -> Country:
    async with mutation(session):
        row = await lock_country(session, country_id)
        if not active and await active_exists(session, country_id=country_id):
            conflict("Country has active locations; deactivate them first")
        before = await describe(session, row)
        row.is_active = active
        await session.flush()
        await record_changed(session, row, actor_id, "STATUS_UPDATED", before)
    return row
