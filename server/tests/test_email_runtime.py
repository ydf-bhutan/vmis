import asyncio

import httpx
import pytest

from app.core.config import Settings
from app.main import app, lifespan
from app.modules.emails.services import runtime
from app.modules.emails.services.worker import EmailWorker


def settings(**overrides):
    return Settings(
        _env_file=None,
        database_url="postgresql+asyncpg://test:test@localhost/test",
        jwt_secret_key="test-secret-that-is-longer-than-32-characters",
        storage_enabled=False,
        email_enabled=True,
        email_smtp_username="synthetic@example.com",
        email_smtp_password="test-app-password",
        email_from_address="synthetic@example.com",
        email_worker_in_app=True,
    ).model_copy(update=overrides)


class Transport:
    def __init__(self):
        self.closed = False

    async def close(self):
        self.closed = True


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "overrides", [{"email_enabled": False}, {"email_worker_in_app": False}]
)
async def test_disabled_embedded_worker_does_not_initialize_transport(
    monkeypatch, overrides
):
    def prohibited(*args, **kwargs):
        raise AssertionError(
            "Disabled worker must not initialize SMTP or database sessions"
        )

    monkeypatch.setattr(runtime, "SMTPTransport", prohibited)
    monkeypatch.setattr(runtime, "get_session_factory", prohibited)
    async with runtime.app_email_worker(settings(**overrides)):
        pass


@pytest.mark.asyncio
async def test_api_lifespan_runs_worker_without_blocking_and_closes_on_shutdown(
    monkeypatch,
):
    started, release = asyncio.Event(), asyncio.Event()
    transport = Transport()
    monkeypatch.setattr("app.main.get_settings", lambda: settings())
    monkeypatch.setattr(runtime, "SMTPTransport", lambda configured: transport)
    monkeypatch.setattr(runtime, "get_session_factory", lambda: None)

    async def tick(self):
        started.set()
        await release.wait()
        return {"dispatched": 0, "claimed": 0}

    monkeypatch.setattr(EmailWorker, "tick", tick)
    async with lifespan(app):
        await asyncio.wait_for(started.wait(), 1)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://testserver"
        ) as client:
            assert (await client.get("/")).status_code == 200
        assert not transport.closed
        release.set()
    assert transport.closed
    assert not [
        task
        for task in asyncio.all_tasks()
        if task.get_name() == "vmis-email-worker" and not task.done()
    ]


@pytest.mark.asyncio
async def test_shutdown_timeout_cancels_worker_and_closes_transport(monkeypatch):
    started = asyncio.Event()
    transport = Transport()
    monkeypatch.setattr(runtime, "SMTPTransport", lambda configured: transport)
    monkeypatch.setattr(runtime, "get_session_factory", lambda: None)

    async def tick(self):
        started.set()
        await asyncio.Event().wait()

    monkeypatch.setattr(EmailWorker, "tick", tick)
    original_wait_for = asyncio.wait_for

    async def short_shutdown(awaitable, timeout):
        assert timeout == 35
        return await original_wait_for(awaitable, 0.01)

    async with runtime.app_email_worker(settings()):
        await original_wait_for(started.wait(), 1)
        monkeypatch.setattr(runtime.asyncio, "wait_for", short_shutdown)
    assert transport.closed
    assert not [
        task
        for task in asyncio.all_tasks()
        if task.get_name() == "vmis-email-worker" and not task.done()
    ]
