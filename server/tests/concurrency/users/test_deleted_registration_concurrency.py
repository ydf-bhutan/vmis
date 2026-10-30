"""Only one competing registration can reclaim retained login identifiers."""

import asyncio
import os
import uuid

import pytest
from fastapi import HTTPException
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.db.models import register_models
from app.modules.onboarding.services.common import now
from app.modules.roles.models import Role, UserRole
from app.modules.users.models import User, UserProfile, UserStatus
from app.modules.users.schemas import VolunteerRegister
from app.modules.users.services import volunteers
from tests.support.environment import validate_test_database_url

TEST_URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.skipif(not TEST_URL, reason="Requires migrated disposable PostgreSQL"),
]


async def test_competing_registrations_reclaim_deleted_identity_once(monkeypatch):
    assert TEST_URL
    register_models()
    engine = create_async_engine(validate_test_database_url(TEST_URL))
    actor_id, deleted_id = uuid.uuid4(), uuid.uuid4()
    prefix = f"reregister-{uuid.uuid4().hex}"
    email = f"{prefix}@example.com"
    created_role_id = None
    try:
        async with AsyncSession(engine) as db:
            role = await db.scalar(select(Role).where(Role.code == "VOLUNTEER"))
            if role is None:
                role = Role(code="VOLUNTEER", name="Volunteer", is_active=True)
                db.add(role)
                await db.flush()
                created_role_id = role.id
            db.add(
                User(
                    id=actor_id,
                    email=f"{prefix}-actor@example.com",
                    username=f"{prefix}-actor",
                    password_hash="unused",
                    status=UserStatus.ACTIVE,
                )
            )
            await db.flush()
            db.add(
                User(
                    id=deleted_id,
                    email=email,
                    username=prefix,
                    password_hash="unused",
                    status=UserStatus.DEACTIVATED,
                    deleted_at=now(),
                    deleted_by_user_id=actor_id,
                    deletion_reason="Synthetic deleted account",
                )
            )
            await db.commit()

        # Both transactions pass the friendly duplicate check before either
        # inserts, proving that the database also enforces the live claim.
        checked = 0
        ready = asyncio.Event()
        lookup = volunteers.find_duplicate

        async def simultaneous_lookup(*args, **kwargs):
            nonlocal checked
            duplicate = await lookup(*args, **kwargs)
            assert duplicate is None
            checked += 1
            if checked == 2:
                ready.set()
            await asyncio.wait_for(ready.wait(), timeout=10)
            return duplicate

        monkeypatch.setattr(volunteers, "find_duplicate", simultaneous_lookup)
        data = VolunteerRegister(
            email=email,
            username=prefix,
            password="concurrent-registration-123",
            first_name="Fresh account",
        )

        async def register():
            async with AsyncSession(engine, expire_on_commit=False) as db:
                try:
                    account = await volunteers.register_volunteer(db, data)
                    assert account.id != deleted_id
                    return 201
                except HTTPException as error:
                    return error.status_code

        results = await asyncio.wait_for(
            asyncio.gather(register(), register()), timeout=20
        )
        assert sorted(results) == [201, 409]
        async with AsyncSession(engine) as db:
            accounts = list(
                await db.scalars(select(User).where(func.lower(User.email) == email))
            )
            assert len(accounts) == 2
            assert sum(user.deleted_at is None for user in accounts) == 1
    finally:
        async with AsyncSession(engine) as db:
            ids = list(await db.scalars(select(User.id).where(User.email == email)))
            if ids:
                await db.execute(delete(UserRole).where(UserRole.user_id.in_(ids)))
                await db.execute(
                    delete(UserProfile).where(UserProfile.user_id.in_(ids))
                )
                await db.execute(delete(User).where(User.id.in_(ids)))
            await db.execute(delete(User).where(User.id == actor_id))
            if created_role_id:
                await db.execute(delete(Role).where(Role.id == created_role_id))
            await db.commit()
        await engine.dispose()
