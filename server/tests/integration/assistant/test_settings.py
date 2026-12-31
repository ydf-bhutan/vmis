import asyncio
import json
import uuid

import httpx
import pytest
from asgi_lifespan import LifespanManager
from fastapi import HTTPException
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.core.config import get_settings
from app.main import app
from app.modules.assistant.models import AssistantCredential, AssistantSettings
from app.modules.assistant.routers import chat as chat_router
from app.modules.assistant.routers import settings as assistant_router
from app.modules.assistant.schemas.assistant import AssistantSettingsUpdate
from app.modules.assistant.services import streaming
from app.modules.assistant.services.credentials import decrypt_key, encrypt_key
from app.modules.audit.models import AuditLog
from app.modules.audit.services.ingestion import drain_batch
from app.modules.auth.services.security import create_access_token
from app.modules.onboarding.services.common import WorkflowActor, get_actor
from app.modules.users.models import User
from tests.support.factories import make_user


@pytest.fixture(autouse=True)
def mock_stream_admission(monkeypatch):
    from unittest.mock import AsyncMock

    monkeypatch.setattr(
        streaming.admission, "acquire", AsyncMock(return_value=(object(), None))
    )
    monkeypatch.setattr(streaming.admission, "release", AsyncMock())
    monkeypatch.setattr(streaming.admission, "valid", AsyncMock(return_value=True))


@pytest.mark.asyncio
async def test_settings_permissions_versions_and_audit(api_client, db_session):
    suffix = uuid.uuid4().hex[:10]
    user = make_user(username=f"vimo-{suffix}", email=f"vimo-{suffix}@example.test")
    db_session.add(user)
    await db_session.commit()
    endpoint = "/api/v1/admin/assistant-settings"
    payload = {
        "version": 0,
        "provider": "ollama",
        "model": "local-model",
        "enabled": True,
    }

    # Even a signed-in actor cannot read or edit without the dedicated grants.
    actor = WorkflowActor(user.id, frozenset(), frozenset(), True)
    app.dependency_overrides[get_actor] = lambda: actor
    assert (await api_client.get(endpoint)).status_code == 403
    assert (await api_client.put(endpoint, json=payload)).status_code == 403

    actor = WorkflowActor(
        user.id, frozenset({"assistant.settings.read"}), frozenset(), True
    )
    assert (await api_client.get(endpoint)).status_code == 200
    assert (await api_client.put(endpoint, json=payload)).status_code == 403

    actor = WorkflowActor(
        user.id,
        frozenset({"assistant.settings.read", "assistant.settings.update"}),
        frozenset(),
        True,
    )
    response = await api_client.put(
        endpoint,
        json={
            **payload,
            "capabilities": {"reporting": False},
            "daily_request_limit": 40,
            "monthly_budget_cents": 2500,
        },
    )
    assert response.status_code == 200, response.text
    assert response.json()["data"]["version"] == 1
    assert response.json()["data"]["configured"] is True
    assert response.json()["data"]["api_key_saved"] is False
    assert response.json()["data"]["daily_request_limit"] == 40
    assert response.json()["data"]["monthly_budget_cents"] == 2500
    assert response.json()["data"]["monthly_committed_micros"] == 0
    assert response.json()["data"]["monthly_resets_at"].endswith("+06:00")
    assert response.json()["data"]["capabilities"] == {
        "guidance": True,
        "personal": True,
        "coordination": True,
        "reporting": False,
        "actions": True,
    }
    assert (await api_client.put(endpoint, json=payload)).status_code == 409

    response = await api_client.put(
        endpoint, json={**payload, "version": 1, "model": "second-model"}
    )
    assert response.status_code == 200
    assert response.json()["data"]["version"] == 2
    assert response.json()["data"]["capabilities"]["reporting"] is False
    assert response.json()["data"]["daily_request_limit"] == 40
    assert (
        await db_session.get(AssistantSettings, 1, populate_existing=True)
    ).model == "second-model"
    await db_session.commit()
    await drain_batch(db_session)
    logs = (
        await db_session.scalars(
            select(AuditLog).where(
                AuditLog.entity_type == "assistant_settings",
                AuditLog.actor_user_id == actor.user_id,
            )
        )
    ).all()
    assert len(logs) == 2
    assert any(
        log.changes
        == {
            "version": 2,
            "changed_fields": ["model"],
            "before": {"model": "local-model"},
            "after": {"model": "second-model"},
        }
        for log in logs
    )
    assert any(
        "capabilities.reporting" in log.changes["changed_fields"] for log in logs
    )
    assert any(
        {"daily_request_limit", "monthly_budget_cents"}.issubset(
            log.changes["changed_fields"]
        )
        for log in logs
    )


@pytest.mark.asyncio
async def test_provider_keys_are_encrypted_write_only_and_isolated(
    api_client, db_session
):
    suffix = uuid.uuid4().hex[:10]
    user = make_user(username=f"vimo-{suffix}", email=f"vimo-{suffix}@example.test")
    db_session.add(user)
    await db_session.commit()
    actor = WorkflowActor(
        user.id,
        frozenset({"assistant.settings.read", "assistant.settings.update"}),
        frozenset(),
        True,
    )
    app.dependency_overrides[get_actor] = lambda: actor
    endpoint = "/api/v1/admin/assistant-settings"
    secret = "synthetic-private-provider-key"
    payload = {
        "version": 0,
        "provider": "gemini",
        "model": "test-model",
        "enabled": True,
        "api_key": secret,
    }
    response = await api_client.put(endpoint, json=payload)
    assert response.status_code == 200, response.text
    assert secret not in response.text
    assert response.json()["data"]["api_key_saved"] is True
    row = await db_session.get(AssistantCredential, "gemini")
    assert secret.encode() not in row.ciphertext
    assert decrypt_key(get_settings(), "gemini", row.ciphertext) == secret
    response = await api_client.get(endpoint)
    assert secret not in response.text
    # Invalid input must never be echoed in validation errors.
    response = await api_client.put(
        endpoint, json={**payload, "version": 1, "api_key": secret + " invalid"}
    )
    assert response.status_code == 422
    assert secret not in response.text
    # Another provider must not inherit the Gemini key.
    response = await api_client.put(
        endpoint,
        json={"version": 1, "provider": "openai", "model": "test", "enabled": True},
    )
    assert response.status_code == 422
    response = await api_client.put(
        endpoint,
        json={
            "version": 1,
            "provider": "gemini",
            "model": "test-model",
            "enabled": False,
            "clear_api_key": True,
        },
    )
    assert response.status_code == 200
    assert response.json()["data"]["api_key_saved"] is False
    assert (
        await db_session.get(AssistantCredential, "gemini", populate_existing=True)
        is None
    )
    await db_session.commit()
    await drain_batch(db_session)
    logs = (
        await db_session.scalars(
            select(AuditLog).where(AuditLog.actor_user_id == actor.user_id)
        )
    ).all()
    assert logs
    assert secret not in str([log.changes for log in logs])


@pytest.mark.asyncio
async def test_configure_inactive_provider_then_activate_without_losing_models(
    api_client, db_session
):
    suffix = uuid.uuid4().hex[:10]
    user = make_user(username=f"vimo-{suffix}", email=f"vimo-{suffix}@example.test")
    db_session.add(user)
    await db_session.commit()
    actor = WorkflowActor(
        user.id,
        frozenset({"assistant.settings.read", "assistant.settings.update"}),
        frozenset(),
        True,
    )
    app.dependency_overrides[get_actor] = lambda: actor
    endpoint = "/api/v1/admin/assistant-settings"
    response = await api_client.put(
        endpoint,
        json={
            "version": 0,
            "provider": "ollama",
            "model": "local-model",
            "enabled": True,
        },
    )
    assert response.status_code == 200
    response = await api_client.put(
        endpoint,
        json={
            "version": 1,
            "provider": "ollama",
            "model": "local-model",
            "enabled": True,
            "edit_provider": "gemini",
            "edit_model": "gemini-model",
            "api_key": "fake-gemini-key",
            "activate": False,
        },
    )
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["provider"] == "ollama" and data["model"] == "local-model"
    entries = {entry["provider"]: entry for entry in data["providers"]}
    assert entries["gemini"]["model"] == "gemini-model"
    assert entries["gemini"]["api_key_saved"] is True
    assert "fake-gemini-key" not in response.text
    response = await api_client.put(
        endpoint,
        json={
            "version": 2,
            "provider": "ollama",
            "model": "local-model",
            "enabled": True,
            "edit_provider": "gemini",
            "edit_model": "gemini-model",
            "activate": True,
        },
    )
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["provider"] == "gemini" and data["model"] == "gemini-model"
    assert {entry["provider"]: entry for entry in data["providers"]}["ollama"][
        "model"
    ] == "local-model"


@pytest.mark.asyncio
async def test_missing_provider_key_does_not_enable_chat(api_client, db_session):
    suffix = uuid.uuid4().hex[:10]
    user = make_user(username=f"vimo-{suffix}", email=f"vimo-{suffix}@example.test")
    db_session.add(user)
    await db_session.commit()
    actor = WorkflowActor(
        user.id, frozenset({"assistant.settings.update"}), frozenset(), True
    )
    app.dependency_overrides[get_actor] = lambda: actor
    response = await api_client.put(
        "/api/v1/admin/assistant-settings",
        json={"version": 0, "provider": "openai", "model": "model", "enabled": True},
    )
    assert response.status_code == 422
    assert await db_session.get(AssistantSettings, 1) is None


@pytest.mark.asyncio
async def test_concurrent_settings_updates_do_not_overwrite_each_other(
    integration_engine,
):
    factory = async_sessionmaker(integration_engine, expire_on_commit=False)
    suffix = uuid.uuid4().hex[:10]
    user = make_user(username=f"vimo-{suffix}", email=f"vimo-{suffix}@example.test")
    actor = WorkflowActor(
        user.id, frozenset({"assistant.settings.update"}), frozenset(), True
    )
    async with factory() as db:
        db.add(user)
        db.add(
            AssistantSettings(
                id=1, version=1, provider="ollama", model="initial", enabled=False
            )
        )
        await db.commit()

    async def update(model):
        async with factory() as session:
            return await assistant_router.update_settings(
                AssistantSettingsUpdate(
                    version=1, provider="ollama", model=model, enabled=False
                ),
                actor,
                session,
                get_settings(),
            )

    try:
        results = await asyncio.gather(
            update("first"), update("second"), return_exceptions=True
        )
        assert (
            sum(
                isinstance(result, HTTPException) and result.status_code == 409
                for result in results
            )
            == 1
        )
        assert sum(not isinstance(result, Exception) for result in results) == 1
        async with factory() as db:
            row = await db.get(AssistantSettings, 1)
            assert row.version == 2
            assert row.model in {"first", "second"}
    finally:
        async with factory() as db:
            await db.execute(delete(AssistantSettings).where(AssistantSettings.id == 1))
            await db.execute(delete(User).where(User.id == user.id))
            await db.commit()


@pytest.mark.asyncio
async def test_real_bearer_auth_and_stream_with_mock_provider(
    integration_engine, monkeypatch
):
    factory = async_sessionmaker(integration_engine, expire_on_commit=False)
    suffix = uuid.uuid4().hex[:10]
    user = make_user(username=f"vimo-{suffix}", email=f"vimo-{suffix}@example.test")
    settings = get_settings().model_copy(
        update={
            "vimo_chat_requests_per_minute": 2,
        }
    )
    token = create_access_token(user.id, settings, auth_version=0)
    monkeypatch.setattr(chat_router, "get_settings", lambda: settings)

    async def fake_provider(config, messages, client, *args):
        assert config.key == "synthetic-saved-key"
        assert messages[-1].content == "Hello"
        yield "first"
        yield " second"

    monkeypatch.setattr(streaming, "stream_text", fake_provider)
    async with factory() as db:
        db.add(user)
        db.add(
            AssistantCredential(
                provider="openai",
                ciphertext=encrypt_key(settings, "openai", "synthetic-saved-key"),
            )
        )
        db.add(
            AssistantSettings(
                id=1, version=1, provider="openai", model="test-model", enabled=True
            )
        )
        await db.commit()
    try:
        async with (
            LifespanManager(app),
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="https://api.vmis.test"
            ) as client,
        ):
            payload = {"messages": [{"role": "user", "content": "Hello"}]}
            assert (
                await client.post("/api/v1/assistant/chat/stream", json=payload)
            ).status_code == 401
            invalid = await client.post(
                "/api/v1/assistant/chat/stream",
                json={
                    "messages": [{"role": "system", "content": "private-chat-content"}]
                },
                headers={"Authorization": f"Bearer {token}"},
            )
            assert invalid.status_code == 422
            assert "private-chat-content" not in invalid.text
            assert invalid.headers["cache-control"] == "no-store"
            result = await client.post(
                "/api/v1/assistant/chat/stream",
                json=payload,
                headers={"Authorization": f"Bearer {token}"},
            )
            assert result.status_code == 200
            assert result.headers["content-type"].startswith("text/event-stream")
            assert '"text": "first"' in result.text
            assert '"text": " second"' in result.text
            assert "event: done" in result.text
            concurrent = await asyncio.gather(
                *(
                    client.post(
                        "/api/v1/assistant/chat/stream",
                        json=payload,
                        headers={"Authorization": f"Bearer {token}"},
                    )
                    for _ in range(4)
                )
            )
            assert sorted(response.status_code for response in concurrent) == [
                200,
                429,
                429,
                429,
            ]
    finally:
        async with factory() as db:
            await db.execute(delete(AssistantSettings).where(AssistantSettings.id == 1))
            await db.execute(
                delete(AssistantCredential).where(
                    AssistantCredential.provider == "openai"
                )
            )
            await db.execute(delete(User).where(User.id == user.id))
            await db.commit()


@pytest.mark.asyncio
async def test_chat_streams_from_a_real_local_ollama_protocol_server(
    integration_engine, monkeypatch
):
    requests = []

    async def handle(reader, writer):
        header = await reader.readuntil(b"\r\n\r\n")
        lines = header.decode("ascii").split("\r\n")
        length = next(
            int(line.split(":", 1)[1])
            for line in lines
            if line.lower().startswith("content-length:")
        )
        requests.append(json.loads(await reader.readexactly(length)))
        writer.write(
            b"HTTP/1.1 200 OK\r\nContent-Type: application/x-ndjson\r\nTransfer-Encoding: chunked\r\nConnection: close\r\n\r\n"
        )
        for item in (
            {"message": {"role": "assistant", "content": "live"}, "done": False},
            {"message": {"role": "assistant", "content": " stream"}, "done": False},
            {"message": {"role": "assistant", "content": ""}, "done": True},
        ):
            chunk = (json.dumps(item) + "\n").encode()
            writer.write(f"{len(chunk):x}\r\n".encode() + chunk + b"\r\n")
            await writer.drain()
            await asyncio.sleep(0.01)
        writer.write(b"0\r\n\r\n")
        await writer.drain()
        writer.close()
        await writer.wait_closed()

    server = await asyncio.start_server(handle, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    factory = async_sessionmaker(integration_engine, expire_on_commit=False)
    suffix = uuid.uuid4().hex[:10]
    user = make_user(username=f"vimo-{suffix}", email=f"vimo-{suffix}@example.test")
    settings = get_settings().model_copy(
        update={"vimo_ollama_base_url": f"http://127.0.0.1:{port}"}
    )
    token = create_access_token(user.id, settings, auth_version=0)
    monkeypatch.setattr(chat_router, "get_settings", lambda: settings)
    try:
        async with factory() as db:
            db.add(user)
            db.add(
                AssistantSettings(
                    id=1,
                    version=1,
                    provider="ollama",
                    model="synthetic-model",
                    enabled=True,
                )
            )
            await db.commit()
        async with (
            LifespanManager(app),
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="https://api.vmis.test"
            ) as client,
        ):
            result = await client.post(
                "/api/v1/assistant/chat/stream",
                json={"messages": [{"role": "user", "content": "Hello"}]},
                headers={"Authorization": f"Bearer {token}"},
            )
            assert result.status_code == 200
            assert '"text": "live"' in result.text
            assert '"text": " stream"' in result.text
            assert "event: done" in result.text
            assert requests[0]["messages"][-1] == {"role": "user", "content": "Hello"}
    finally:
        server.close()
        await server.wait_closed()
        async with factory() as db:
            await db.execute(delete(AssistantSettings).where(AssistantSettings.id == 1))
            await db.execute(delete(User).where(User.id == user.id))
            await db.commit()
