from tests.support import geography as fixture_support

pytestmark = fixture_support.pytestmark

import asyncio
import uuid

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.modules.audit.models import AuditOutbox
from app.modules.locations.models import Location, LocationType
from app.modules.locations.schemas.location import LocationCreate
from app.modules.locations.services import location_service
from tests.support.geography import TEST_URL


async def test_concurrent_creation_and_deactivation_cannot_leave_active_child():
    from fastapi import HTTPException

    assert TEST_URL
    engine = create_async_engine(TEST_URL)
    root_id = None
    actor_id = uuid.uuid4()
    try:
        async with AsyncSession(engine, expire_on_commit=False) as session:
            types = dict(
                (
                    await session.execute(select(LocationType.code, LocationType.id))
                ).all()
            )
            root = await location_service.create(
                session,
                LocationCreate(
                    location_type_id=types["DZONGKHAG"], name=f"Race {actor_id.hex}"
                ),
                actor_id=actor_id,
            )
            root_id = root.id

        async def child_create():
            async with AsyncSession(engine, expire_on_commit=False) as session:
                return await location_service.create(
                    session,
                    LocationCreate(
                        location_type_id=types["GEWOG"],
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
        if root_id:
            async with AsyncSession(engine) as session:
                await session.execute(
                    delete(Location).where(Location.parent_id == root_id)
                )
                await session.execute(delete(Location).where(Location.id == root_id))
                await session.execute(
                    delete(AuditOutbox).where(
                        AuditOutbox.payload["actor_user_id"].astext == str(actor_id)
                    )
                )
                await session.commit()
        await engine.dispose()


async def test_location_writers_wait_for_each_other():
    """Two moves checked at the same time could otherwise create a loop together."""
    from fastapi import HTTPException

    from app.modules.locations.schemas.location import LocationMove
    from app.modules.locations.services.common import lock_locations

    assert TEST_URL
    engine = create_async_engine(TEST_URL)
    first_has_lock = asyncio.Event()
    order = []

    async def first():
        async with AsyncSession(engine) as session:
            await lock_locations(session)
            first_has_lock.set()
            await asyncio.sleep(0.3)
            order.append("first")
            await session.rollback()

    async def second():
        await first_has_lock.wait()
        async with AsyncSession(engine) as session:
            try:
                await location_service.move(
                    session,
                    uuid.uuid4(),
                    LocationMove(parent_id=None),
                    actor_id=uuid.uuid4(),
                )
            except HTTPException as error:
                assert error.status_code == 404
            order.append("second")

    try:
        await asyncio.wait_for(asyncio.gather(first(), second()), timeout=15)
        assert order == ["first", "second"]
    finally:
        await engine.dispose()
