"""Compatibility and API lifespan checks after the Celery migration."""

from contextlib import asynccontextmanager

import httpx
import pytest

from app.core.config import Settings
from app.main import app, lifespan
from app.modules.emails.services.runtime import app_email_worker
from app.modules.notifications.services.runtime import app_notification_workers


def test_legacy_runtime_import_uses_celery_supervisor():
    assert app_email_worker is app_notification_workers


@pytest.mark.asyncio
async def test_api_lifespan_owns_notification_runtime_and_stays_responsive(monkeypatch):
    configured = Settings(
        _env_file=None,
        app_env="test",
        database_url="postgresql+asyncpg://test:test@127.0.0.1/test",
        jwt_secret_key="synthetic-secret-at-least-32-characters",
        storage_enabled=False,
        email_enabled=False,
    )
    state = []

    @asynccontextmanager
    async def runtime(settings):
        state.append("started")
        yield
        state.append("closed")

    monkeypatch.setattr("app.main.settings", configured)
    monkeypatch.setattr("app.main.get_settings", lambda: configured)
    monkeypatch.setattr("app.main.app_notification_workers", runtime)
    async with lifespan(app):
        assert state == ["started"]
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://testserver"
        ) as client:
            assert (await client.get("/")).status_code == 200
    assert state == ["started", "closed"]
