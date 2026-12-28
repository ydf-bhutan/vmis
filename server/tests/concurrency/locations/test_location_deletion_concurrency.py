"""Independent-session race with a writer outside the geography country lock."""

import asyncio
import os
import uuid

import pytest
from fastapi import HTTPException
from sqlalchemy import delete, select
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.db.models import register_models
from app.modules.audit.models import AuditOutbox
from app.modules.locations.models import Country, Location, LocationType
from app.modules.locations.services.deletion import remove
from app.modules.users.models import User, UserProfile, UserStatus

TEST_URL = os.environ.get("TEST_DATABASE_URL")


@pytest.mark.asyncio
@pytest.mark.skipif(not TEST_URL, reason="Requires a migrated disposable test database")
async def test_concurrent_reference_and_delete_cannot_both_commit():
    assert TEST_URL
    url = make_url(TEST_URL)
    assert url.host in {"localhost", "127.0.0.1"} and any(
        marker in (url.database or "") for marker in ("test", "validation")
    )
    register_models()
    engine = create_async_engine(TEST_URL)
    user_id, country_id, type_id, location_id = [uuid.uuid4() for _ in range(4)]
    try:
        async with AsyncSession(engine) as db:
            db.add_all(
                [
                    User(
                        id=user_id,
                        username=f"delete_race_{user_id.hex}",
                        email=f"{user_id.hex}@example.test",
                        password_hash="unused-test-only",
                        status=UserStatus.ACTIVE,
                    ),
                    Country(id=country_id, name="Deletion race test"),
                ]
            )
            await db.flush()
            db.add(
                LocationType(
                    id=type_id,
                    country_id=country_id,
                    code="ROOT",
                    name="Root",
                    category="OTHER",
                    level_order=10,
                )
            )
            await db.flush()
            db.add(
                Location(
                    id=location_id,
                    country_id=country_id,
                    location_type_id=type_id,
                    name="Deletion race root",
                )
            )
            await db.commit()

        async def deleting():
            async with AsyncSession(engine, expire_on_commit=False) as db:
                try:
                    await remove(db, "areas", location_id, user_id)
                    return True
                except HTTPException as error:
                    assert error.status_code == 409
                    return False

        async def referencing():
            async with AsyncSession(engine) as db:
                db.add(
                    UserProfile(
                        user_id=user_id, country_id=country_id, location_id=location_id
                    )
                )
                try:
                    await db.commit()
                    return True
                except IntegrityError:
                    await db.rollback()
                    return False

        deleted, referenced = await asyncio.wait_for(
            asyncio.gather(deleting(), referencing()), timeout=15
        )
        assert deleted != referenced
        async with AsyncSession(engine) as db:
            profile = await db.get(UserProfile, user_id)
            location = await db.get(Location, location_id)
            assert (
                (profile is not None and location is not None)
                if referenced
                else (profile is None and location is None)
            )
            audits = list(
                (
                    await db.scalars(
                        select(AuditOutbox).where(
                            AuditOutbox.payload["entity_id"].astext == str(location_id)
                        )
                    )
                ).all()
            )
            assert len(audits) == int(deleted)
    finally:
        async with AsyncSession(engine) as db:
            await db.execute(delete(UserProfile).where(UserProfile.user_id == user_id))
            await db.execute(
                delete(AuditOutbox).where(
                    AuditOutbox.payload["entity_id"].astext == str(location_id)
                )
            )
            await db.execute(delete(Location).where(Location.id == location_id))
            await db.execute(delete(LocationType).where(LocationType.id == type_id))
            await db.execute(delete(Country).where(Country.id == country_id))
            await db.execute(delete(User).where(User.id == user_id))
            await db.commit()
        await engine.dispose()
