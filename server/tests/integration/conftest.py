"""Opt-in real PostgreSQL fixtures. Migrate the disposable target before pytest."""

import os
from collections.abc import AsyncIterator

import httpx
import pytest
import pytest_asyncio
from asgi_lifespan import LifespanManager
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from tests.support.deletion import deletion  # noqa: F401 - shared pytest fixture
from tests.support.email import mail  # noqa: F401 - shared pytest fixture
from tests.support.environment import validate_test_database_url
from tests.support.files import files_api  # noqa: F401 - shared pytest fixture
from tests.support.geography import api  # noqa: F401 - shared pytest fixture
from tests.support.onboarding import workflow  # noqa: F401 - shared pytest fixture


@pytest.fixture
def test_database_url() -> str:
    value = os.environ.get("TEST_DATABASE_URL")
    if not value:
        pytest.fail(
            "TEST_DATABASE_URL is required; integration infrastructure must not silently skip."
        )
    return validate_test_database_url(value)


@pytest_asyncio.fixture
async def integration_engine(test_database_url: str) -> AsyncIterator[AsyncEngine]:
    engine = create_async_engine(test_database_url, poolclass=NullPool)
    try:
        yield engine
    finally:
        await engine.dispose()


@pytest_asyncio.fixture
async def db_session(integration_engine: AsyncEngine) -> AsyncIterator[AsyncSession]:
    async with integration_engine.connect() as connection:
        transaction = await connection.begin()
        try:
            async with AsyncSession(
                bind=connection,
                expire_on_commit=False,
                join_transaction_mode="create_savepoint",
            ) as session:
                yield session
        finally:
            await transaction.rollback()


@pytest_asyncio.fixture
async def api_client(db_session: AsyncSession) -> AsyncIterator[httpx.AsyncClient]:
    from app.db.session import get_db
    from app.main import app

    previous = app.dependency_overrides.copy()

    async def override_db() -> AsyncIterator[AsyncSession]:
        yield db_session

    app.dependency_overrides[get_db] = override_db
    try:
        async with (
            LifespanManager(app),
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app),
                base_url="https://api.vmis.test",
                headers={"Origin": "http://localhost:3000"},
            ) as client,
        ):
            yield client
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous)
