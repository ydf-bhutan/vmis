import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest
from fastapi import FastAPI
from pydantic import SecretStr

from app.core.config import get_settings
from app.db.session import get_db
from app.modules.auth.routers import auth
from app.modules.auth.services import password_recovery
from app.modules.users.models import UserStatus
from tests.support.factories import make_request


@pytest.fixture
def recovery(settings, monkeypatch):
    settings = settings.model_copy(
        update={"email_enabled": True, "turnstile_secret_key": SecretStr("test")}
    )
    admit = AsyncMock(return_value=True)
    monkeypatch.setattr(password_recovery, "admit_identity", admit)
    monkeypatch.setattr(password_recovery, "delay_recovery_response", AsyncMock())
    lookup = AsyncMock()
    queue = AsyncMock()
    monkeypatch.setattr(password_recovery, "get_user_by_email_for_update", lookup)
    monkeypatch.setattr(password_recovery, "queue_account_link", queue)
    capture = AsyncMock()
    monkeypatch.setattr(password_recovery, "capture", capture)
    return settings, admit, lookup, queue, capture


@pytest.mark.asyncio
@pytest.mark.parametrize("eligible", [True, False])
async def test_recovery_queues_only_for_eligible_account(recovery, eligible):
    settings, admit, lookup, queue, capture = recovery
    session = AsyncMock(get=AsyncMock(return_value=None))
    request = make_request()
    lookup.return_value = (
        SimpleNamespace(
            id=uuid.uuid4(), status=UserStatus.ACTIVE, email_verified_at=True
        )
        if eligible
        else None
    )
    assert (
        await password_recovery.request_password_recovery(
            session, settings, "Person@example.org", request
        )
        is None
    )
    assert queue.await_count == int(eligible)
    if eligible:
        capture.assert_awaited_once_with(
            session,
            actor_user_id=None,
            action="PASSWORD_RECOVERY_QUEUED",
            entity_type="user",
            entity_id=lookup.return_value.id,
        )
    else:
        capture.assert_not_awaited()
    lookup.assert_awaited_once_with(session, "person@example.org")
    admit.assert_awaited_once_with(
        request, "recovery_recipient", "person@example.org", silent=True
    )
    session.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_recovery_cooldown_and_unavailable_limiter_do_not_queue(recovery):
    settings, admit, lookup, queue, capture = recovery
    session = AsyncMock(get=AsyncMock(return_value=None))
    admit.return_value = False
    await password_recovery.request_password_recovery(
        session, settings, "person@example.org", make_request()
    )
    lookup.assert_not_awaited()
    queue.assert_not_awaited()
    capture.assert_not_awaited()


@pytest.mark.asyncio
async def test_recovery_route_requires_action_bound_turnstile(recovery, monkeypatch):
    settings, _, lookup, _, _ = recovery
    lookup.return_value = None
    app = FastAPI()
    app.include_router(auth.router)
    app.dependency_overrides[get_db] = lambda: AsyncMock(
        get=AsyncMock(return_value=None)
    )
    app.dependency_overrides[get_settings] = lambda: settings
    provider = MagicMock()
    provider.__aenter__.return_value.post = AsyncMock()
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        monkeypatch.setattr(httpx, "AsyncClient", lambda **_: provider)
        path = "/api/v1/auth/forgot-password"
        body = {"email": "person@example.org"}
        assert (await client.post(path, json=body)).status_code == 403
        headers = {"X-Turnstile-Token": "proof"}
        for action, status in [("login", 403), ("password_recovery", 202)]:
            provider.__aenter__.return_value.post.return_value = httpx.Response(
                200,
                request=httpx.Request("POST", "https://challenges.cloudflare.com"),
                json={"success": True, "action": action, "hostname": "localhost"},
            )
            response = await client.post(path, json=body, headers=headers)
            assert response.status_code == status
        assert response.headers["cache-control"] == "no-store"
        assert response.json()["data"] is None
        lookup.assert_awaited_once()


@pytest.mark.asyncio
async def test_set_password_requires_matching_turnstile(recovery, monkeypatch):
    settings, _, _, _, _ = recovery
    app = FastAPI()
    app.include_router(auth.router)
    app.dependency_overrides[get_db] = lambda: AsyncMock()
    app.dependency_overrides[get_settings] = lambda: settings
    save = AsyncMock()
    monkeypatch.setattr(auth, "set_password_from_account_token", save)
    provider = MagicMock()
    provider.__aenter__.return_value.post = AsyncMock()
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        monkeypatch.setattr(httpx, "AsyncClient", lambda **_: provider)
        body = {"token": "x" * 32, "password": "a secure password"}
        path = "/api/v1/auth/set-password"
        assert (await client.post(path, json=body)).status_code == 403
        headers = {"X-Turnstile-Token": "proof"}
        for action, status in [("login", 403), ("set_password", 200)]:
            provider.__aenter__.return_value.post.return_value = httpx.Response(
                200,
                request=httpx.Request("POST", "https://challenges.cloudflare.com"),
                json={"success": True, "action": action, "hostname": "localhost"},
            )
            assert (
                await client.post(path, json=body, headers=headers)
            ).status_code == status
        save.assert_awaited_once()
