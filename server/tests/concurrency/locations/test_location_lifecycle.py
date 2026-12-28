from tests.support import geography as fixture_support

pytestmark = fixture_support.pytestmark

import asyncio
import uuid

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.modules.audit.models import AuditOutbox
from app.modules.locations.models import Country, Location, LocationType
from app.modules.locations.schemas.country import CountryCreate
from app.modules.locations.schemas.location import LocationCreate
from app.modules.locations.schemas.location_type import LocationTypeCreate
from app.modules.locations.services import (
    country_service,
    location_service,
    location_type_service,
)
from tests.support.geography import TEST_URL


async def test_concurrent_creation_and_deactivation_cannot_leave_active_child():
    from fastapi import HTTPException

    assert TEST_URL
    engine = create_async_engine(TEST_URL)
    country_id = None
    actor_id = uuid.uuid4()
    try:
        async with AsyncSession(engine, expire_on_commit=False) as session:
            c = await country_service.create(
                session,
                CountryCreate(name="Concurrent validation"),
                actor_id=actor_id,
            )
            country_id = c.id
            rt = await location_type_service.create(
                session,
                LocationTypeCreate(
                    country_id=c.id,
                    code="ROOT",
                    name="Root",
                    category="OTHER",
                    level_order=10,
                ),
                actor_id=actor_id,
            )
            ct = await location_type_service.create(
                session,
                LocationTypeCreate(
                    country_id=c.id,
                    code="CHILD",
                    name="Child",
                    category="OTHER",
                    level_order=20,
                ),
                actor_id=actor_id,
            )
            root = await location_service.create(
                session,
                LocationCreate(country_id=c.id, location_type_id=rt.id, name="Root"),
                actor_id=actor_id,
            )

        async def child_create():
            async with AsyncSession(engine, expire_on_commit=False) as session:
                return await location_service.create(
                    session,
                    LocationCreate(
                        country_id=c.id,
                        location_type_id=ct.id,
                        parent_id=root.id,
                        name="Race child",
                    ),
                    actor_id=actor_id,
                )

        async def deactivate():
            async with AsyncSession(engine, expire_on_commit=False) as session:
                return await location_service.set_active(
                    session, root.id, False, actor_id=actor_id
                )

        results = await asyncio.gather(
            child_create(), deactivate(), return_exceptions=True
        )
        assert (
            sum(
                isinstance(result, HTTPException) and result.status_code == 409
                for result in results
            )
            == 1
        )
        async with AsyncSession(engine, expire_on_commit=False) as session:
            parent = await session.get(Location, root.id)
            child = await session.scalar(
                select(Location).where(Location.parent_id == root.id)
            )
            assert child is None or not child.is_active or parent.is_active
    finally:
        if country_id:
            async with AsyncSession(engine) as session:
                await session.execute(
                    delete(Location).where(
                        Location.country_id == country_id,
                        Location.parent_id.is_not(None),
                    )
                )
                await session.execute(
                    delete(Location).where(Location.country_id == country_id)
                )
                await session.execute(
                    delete(LocationType).where(LocationType.country_id == country_id)
                )
                await session.execute(delete(Country).where(Country.id == country_id))
                await session.execute(
                    delete(AuditOutbox).where(
                        AuditOutbox.payload["actor_user_id"].astext == str(actor_id)
                    )
                )
                await session.commit()
        await engine.dispose()
