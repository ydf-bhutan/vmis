import socket
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings


@pytest_asyncio.fixture(autouse=True)
async def block_network(monkeypatch: pytest.MonkeyPatch):
    # Create asyncio's internal Windows socketpair before blocking connections.
    def blocked(*args: object, **kwargs: object) -> None:
        raise AssertionError(
            "Unit tests cannot open network connections; use a fake or an integration test."
        )

    monkeypatch.setattr(socket.socket, "connect", blocked)
    monkeypatch.setattr(socket.socket, "connect_ex", blocked)
    monkeypatch.setattr(socket, "create_connection", blocked)
    yield


@pytest.fixture
def auth_settings() -> Settings:
    return Settings(
        _env_file=None,
        app_env="test",
        database_url="postgresql+asyncpg://test:test@127.0.0.1:1/vmis_test_unit",
        jwt_secret_key="synthetic-unit-test-key-with-at-least-32-characters",
        cors_origins=["https://client.vmis.test"],
        refresh_cookie_secure=True,
    )


@pytest.fixture
def session_mock() -> AsyncMock:
    return AsyncMock(spec=AsyncSession)
