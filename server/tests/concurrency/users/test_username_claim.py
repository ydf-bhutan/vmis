"""An availability response does not reserve a username; concurrent saves stay atomic."""

import asyncio
import os
import uuid

import pytest
from fastapi import HTTPException
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.modules.audit.models import AuditLog
from app.modules.audit.services.ingestion import drain_batch
from app.modules.onboarding.models import WorkflowEvent
from app.modules.onboarding.services.common import WorkflowActor
from app.modules.users.models import User, UserProfile, UserStatus
from app.modules.volunteers.schemas.profile import PersonalProfileUpdate
from app.modules.volunteers.services import profiles
from tests.support.environment import validate_test_database_url

TEST_URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.skipif(not TEST_URL, reason="Requires migrated disposable PostgreSQL"),
]


async def test_only_one_concurrent_save_claims_an_available_username(monkeypatch):
    assert TEST_URL
    engine = create_async_engine(validate_test_database_url(TEST_URL))
    users = [uuid.uuid4(), uuid.uuid4()]
    target = "pema.claim." + uuid.uuid4().hex[:12]
    try:
        async with AsyncSession(engine) as db:
            for identifier in users:
                db.add(
                    User(
                        id=identifier,
                        email=f"{identifier.hex}@example.com",
                        username=identifier.hex,
                        password_hash="unused",
                        status=UserStatus.ACTIVE,
                    )
                )
            await db.flush()
            db.add_all(
                [
                    UserProfile(user_id=identifier, first_name="Pema")
                    for identifier in users
                ]
            )
            await db.commit()
        checked = 0
        ready = asyncio.Event()
        original = profiles.ensure_available

        async def simultaneous_check(*args):
            nonlocal checked
            await original(*args)
            checked += 1
            if checked == 2:
                ready.set()
            await asyncio.wait_for(ready.wait(), timeout=10)

        monkeypatch.setattr(profiles, "ensure_available", simultaneous_check)

        async def save(identifier):
            async with AsyncSession(engine, expire_on_commit=False) as db:
                actor = WorkflowActor(
                    identifier, frozenset({"profile.update"}), frozenset(), True
                )
                try:
                    await profiles.update_personal(
                        db, actor, PersonalProfileUpdate(username=target)
                    )
                    return 200
                except HTTPException as error:
                    assert error.detail["code"] == "USERNAME_TAKEN"
                    return error.status_code

        results = await asyncio.wait_for(
            asyncio.gather(*(save(identifier) for identifier in users)), timeout=20
        )
        assert sorted(results) == [200, 409]
        async with AsyncSession(engine) as db:
            await drain_batch(db)
            assert (
                await db.scalar(
                    select(func.count())
                    .select_from(User)
                    .where(User.username == target)
                )
                == 1
            )
            assert (
                await db.scalar(
                    select(func.count())
                    .select_from(AuditLog)
                    .where(AuditLog.actor_user_id.in_(users))
                )
                == 1
            )
    finally:
        async with AsyncSession(engine) as db:
            await db.execute(delete(AuditLog).where(AuditLog.actor_user_id.in_(users)))
            await db.execute(
                delete(WorkflowEvent).where(WorkflowEvent.recipient_user_id.in_(users))
            )
            await db.execute(delete(UserProfile).where(UserProfile.user_id.in_(users)))
            await db.execute(delete(User).where(User.id.in_(users)))
            await db.commit()
        await engine.dispose()
