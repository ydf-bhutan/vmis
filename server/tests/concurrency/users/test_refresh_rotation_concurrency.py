"""Two browser tabs that refresh together keep the same signed-in session."""

import asyncio
import os
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.core.config import get_settings
from app.db.models import register_models
from app.modules.auth.models import AuthSession
from app.modules.auth.services.auth import rotate_refresh
from app.modules.auth.services.security import hash_refresh_token, new_refresh_token
from app.modules.users.models import User
from tests.support.environment import validate_test_database_url
from tests.support.factories import make_user

TEST_URL = os.environ.get("TEST_DATABASE_URL")
pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.skipif(not TEST_URL, reason="Requires migrated disposable PostgreSQL"),
]


async def test_simultaneous_refreshes_share_one_replacement():
    assert TEST_URL
    register_models()
    engine = create_async_engine(validate_test_database_url(TEST_URL))
    name = f"refresh-{uuid.uuid4().hex}"
    token = new_refresh_token()
    user = make_user(email=f"{name}@example.com", username=name)
    user_id = user.id
    try:
        async with AsyncSession(engine) as db:
            db.add(user)
            await db.flush()
            db.add(
                AuthSession(
                    user_id=user_id,
                    token_hash=hash_refresh_token(token),
                    expires_at=datetime.now(UTC) + timedelta(days=1),
                )
            )
            await db.commit()

        async def refresh() -> str:
            async with AsyncSession(engine, expire_on_commit=False) as db:
                return (await rotate_refresh(db, token, get_settings()))[1]

        # Hold the row so both refreshes wait on the old token before either runs.
        async with AsyncSession(engine) as holder:
            await holder.scalar(
                select(AuthSession)
                .where(AuthSession.user_id == user_id)
                .with_for_update()
            )
            tabs = [asyncio.create_task(refresh()) for _ in range(2)]
            await asyncio.sleep(0.3)
            assert not any(tab.done() for tab in tabs)
            await holder.rollback()
        first, second = await asyncio.wait_for(asyncio.gather(*tabs), 10)
        assert first == second
        async with AsyncSession(engine) as db:
            row = (
                await db.scalars(
                    select(AuthSession).where(AuthSession.user_id == user_id)
                )
            ).one()
            assert row.token_hash == hash_refresh_token(first)
    finally:
        async with AsyncSession(engine) as db:
            await db.execute(delete(User).where(User.id == user_id))
            await db.commit()
        await engine.dispose()
