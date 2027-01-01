import asyncio
import json
import uuid
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException
from pydantic import SecretStr

from app.core.config import get_settings
from app.modules.assistant.agent import model as agent_model
from app.modules.assistant.agent import runner as agent_runner
from app.modules.assistant.agent.events import LookupsFinished, ToolProgress
from app.modules.assistant.models import AssistantCredential
from app.modules.assistant.providers import ProviderError, ThinkingDelta
from app.modules.assistant.routers import chat as router
from app.modules.assistant.schemas.assistant import ChatRequest
from app.modules.assistant.services import streaming


@pytest.fixture(autouse=True)
def admission_mock(monkeypatch):
    monkeypatch.setattr(streaming, "get_session_factory", lambda: lambda: FakeSession())
    monkeypatch.setattr(streaming, "accept_operation", AsyncMock(return_value=None))
    monkeypatch.setattr(streaming, "budget_scope", lambda *_: nullcontext())
    monkeypatch.setattr(
        streaming.admission, "acquire", AsyncMock(return_value=(object(), None))
    )
    monkeypatch.setattr(streaming.admission, "release", AsyncMock())
    monkeypatch.setattr(streaming.admission, "valid", AsyncMock(return_value=True))
    monkeypatch.setattr(
        streaming,
        "load_agent_access",
        AsyncMock(return_value=streaming.AgentAccess(frozenset(), frozenset(), False)),
    )
    monkeypatch.setattr(
        router,
        "get_user_permission_codes",
        AsyncMock(return_value={"assistant.personal.use"}),
    )


class FakeSession:
    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        pass

    async def get(self, model, *_):
        if model is AssistantCredential:
            return None
        return SimpleNamespace(
            enabled=True, provider="openai", model="test-model", version=1
        )

    async def scalar(self, *_):
        return 1

    async def commit(self):
        pass


@pytest.mark.asyncio
async def test_chat_needs_a_vimo_permission_before_usage_is_counted(monkeypatch):
    monkeypatch.setattr(router, "get_session_factory", lambda: lambda: FakeSession())
    monkeypatch.setattr(
        router,
        "get_current_user",
        AsyncMock(return_value=SimpleNamespace(id=uuid.uuid4())),
    )
    monkeypatch.setattr(
        router,
        "get_user_permission_codes",
        AsyncMock(return_value={"events.read", "assistant.settings.read"}),
    )
    provider, usage = AsyncMock(), AsyncMock()
    monkeypatch.setattr(router, "active_provider", provider)
    monkeypatch.setattr(router, "consume_request", usage)
    with pytest.raises(HTTPException) as refused:
        await router.chat(
            SimpleNamespace(headers={"authorization": "Bearer synthetic"}),
            ChatRequest(messages=[{"role": "user", "content": "Hi"}]),
        )
    assert refused.value.status_code == 403
    provider.assert_not_awaited()
    usage.assert_not_awaited()


@pytest.mark.asyncio
async def test_chat_authenticates_and_streams_incremental_events(monkeypatch):
    user_id = uuid.uuid4()
    settings = get_settings().model_copy(
        update={"vimo_openai_api_key": SecretStr("synthetic")}
    )
    monkeypatch.setattr(router, "get_settings", lambda: settings)
    monkeypatch.setattr(router, "get_session_factory", lambda: lambda: FakeSession())
    authenticate = AsyncMock(return_value=SimpleNamespace(id=user_id))
    monkeypatch.setattr(router, "get_current_user", authenticate)

    async def fake_stream(config, messages, client, *args):
        yield ThinkingDelta("Plan")
        yield ToolProgress("Checking your events")
        yield LookupsFinished()
        yield "Hello"
        yield " world"

    monkeypatch.setattr(streaming, "stream_text", fake_stream)
    request = SimpleNamespace(
        app=SimpleNamespace(
            state=SimpleNamespace(
                assistant_runtime=SimpleNamespace(redis=None, http=None)
            )
        ),
        headers={"authorization": "Bearer synthetic"},
        is_disconnected=AsyncMock(return_value=False),
    )
    response = await router.chat(
        request, ChatRequest(messages=[{"role": "user", "content": "Hi"}])
    )
    frames = []
    async for frame in response.body_iterator:
        if frame.startswith("event: done"):
            streaming.admission.release.assert_awaited_once()
        frames.append(frame)
    assert [frame.splitlines()[0] for frame in frames] == [
        "event: start",
        "event: progress",
        "event: composing",
        "event: delta",
        "event: delta",
        "event: done",
    ]
    assert "Plan" not in "".join(frames)
    assert json.loads(frames[1].splitlines()[1][6:]) == {
        "label": "Checking your events"
    }
    assert json.loads(frames[3].splitlines()[1][6:]) == {"text": "Hello"}
    streaming.admission.release.assert_awaited()
    authenticate.assert_awaited_once()


@pytest.mark.asyncio
async def test_real_agent_graph_streams_through_sse(monkeypatch):
    monkeypatch.setattr(
        router,
        "get_settings",
        lambda: get_settings().model_copy(
            update={"vimo_openai_api_key": SecretStr("synthetic")}
        ),
    )
    monkeypatch.setattr(router, "get_session_factory", lambda: lambda: FakeSession())
    monkeypatch.setattr(
        router,
        "get_current_user",
        AsyncMock(return_value=SimpleNamespace(id=uuid.uuid4())),
    )

    async def fake_provider(config, messages, client):
        yield ThinkingDelta("planning")
        yield "streamed"

    monkeypatch.setattr(agent_model, "stream_text", fake_provider)
    monkeypatch.setattr(agent_runner, "build_model", agent_model.VimoChatModel)
    monkeypatch.setattr(agent_runner, "build_tools", lambda *_: [])
    request = SimpleNamespace(
        app=SimpleNamespace(
            state=SimpleNamespace(
                assistant_runtime=SimpleNamespace(redis=None, http=None)
            )
        ),
        headers={"authorization": "Bearer synthetic"},
        is_disconnected=AsyncMock(return_value=False),
    )
    response = await router.chat(
        request, ChatRequest(messages=[{"role": "user", "content": "Hi"}])
    )
    frames = [frame async for frame in response.body_iterator]
    assert [frame.splitlines()[0] for frame in frames] == [
        "event: start",
        "event: delta",
        "event: done",
    ]
    assert "planning" not in "".join(frames)
    assert "streamed" in frames[1]
    streaming.admission.release.assert_awaited_once()


@pytest.mark.asyncio
async def test_real_agent_graph_failure_surfaces_without_done(monkeypatch):
    monkeypatch.setattr(
        router,
        "get_settings",
        lambda: get_settings().model_copy(
            update={"vimo_openai_api_key": SecretStr("synthetic")}
        ),
    )
    monkeypatch.setattr(router, "get_session_factory", lambda: lambda: FakeSession())
    monkeypatch.setattr(
        router,
        "get_current_user",
        AsyncMock(return_value=SimpleNamespace(id=uuid.uuid4())),
    )

    async def fake_provider(config, messages, client):
        yield "partial"
        raise ProviderError("Provider unavailable")

    monkeypatch.setattr(agent_model, "stream_text", fake_provider)
    monkeypatch.setattr(agent_runner, "build_model", agent_model.VimoChatModel)
    monkeypatch.setattr(agent_runner, "build_tools", lambda *_: [])
    request = SimpleNamespace(
        app=SimpleNamespace(
            state=SimpleNamespace(
                assistant_runtime=SimpleNamespace(redis=None, http=None)
            )
        ),
        headers={"authorization": "Bearer synthetic"},
        is_disconnected=AsyncMock(return_value=False),
    )
    response = await router.chat(
        request, ChatRequest(messages=[{"role": "user", "content": "Hi"}])
    )
    frames = [frame async for frame in response.body_iterator]
    assert any("partial" in frame for frame in frames)
    assert any("Provider unavailable" in frame for frame in frames)
    assert all("event: done" not in frame for frame in frames)
    streaming.admission.release.assert_awaited_once()


@pytest.mark.asyncio
async def test_stream_failure_is_not_marked_done(monkeypatch):
    monkeypatch.setattr(
        router,
        "get_settings",
        lambda: get_settings().model_copy(
            update={"vimo_openai_api_key": SecretStr("synthetic")}
        ),
    )
    monkeypatch.setattr(router, "get_session_factory", lambda: lambda: FakeSession())
    monkeypatch.setattr(
        router,
        "get_current_user",
        AsyncMock(return_value=SimpleNamespace(id=uuid.uuid4())),
    )

    async def fake_stream(config, messages, client, *args):
        yield "partial"
        raise ProviderError("The response was interrupted. Please try again.")

    monkeypatch.setattr(streaming, "stream_text", fake_stream)
    request = SimpleNamespace(
        app=SimpleNamespace(
            state=SimpleNamespace(
                assistant_runtime=SimpleNamespace(redis=None, http=None)
            )
        ),
        headers={"authorization": "Bearer synthetic"},
        is_disconnected=AsyncMock(return_value=False),
    )
    response = await router.chat(
        request, ChatRequest(messages=[{"role": "user", "content": "Hi"}])
    )
    frames = [frame async for frame in response.body_iterator]
    assert any(frame.startswith("event: error") for frame in frames)
    assert not any(frame.startswith("event: done") for frame in frames)


@pytest.mark.asyncio
async def test_admission_unavailable_returns_error_without_provider(monkeypatch):
    user_id = uuid.uuid4()
    monkeypatch.setattr(
        router,
        "get_settings",
        lambda: get_settings().model_copy(
            update={"vimo_openai_api_key": SecretStr("synthetic")}
        ),
    )
    monkeypatch.setattr(router, "get_session_factory", lambda: lambda: FakeSession())
    monkeypatch.setattr(
        router, "get_current_user", AsyncMock(return_value=SimpleNamespace(id=user_id))
    )
    monkeypatch.setattr(
        streaming.admission,
        "acquire",
        AsyncMock(side_effect=streaming.admission.AdmissionUnavailable),
    )
    provider = AsyncMock()
    monkeypatch.setattr(streaming, "stream_text", provider)
    request = SimpleNamespace(
        app=SimpleNamespace(
            state=SimpleNamespace(
                assistant_runtime=SimpleNamespace(redis=None, http=None)
            )
        ),
        headers={"authorization": "Bearer synthetic"},
        is_disconnected=AsyncMock(return_value=False),
    )
    response = await router.chat(
        request, ChatRequest(messages=[{"role": "user", "content": "Hi"}])
    )
    frames = [frame async for frame in response.body_iterator]
    assert len(frames) == 1 and "temporarily unavailable" in frames[0]
    provider.assert_not_called()


@pytest.mark.asyncio
async def test_lost_lease_stops_stream_and_closes_provider(monkeypatch):
    user_id = uuid.uuid4()
    monkeypatch.setattr(
        router,
        "get_settings",
        lambda: get_settings().model_copy(
            update={"vimo_openai_api_key": SecretStr("synthetic")}
        ),
    )
    monkeypatch.setattr(router, "get_session_factory", lambda: lambda: FakeSession())
    monkeypatch.setattr(
        router, "get_current_user", AsyncMock(return_value=SimpleNamespace(id=user_id))
    )
    monkeypatch.setattr(streaming.admission, "valid", AsyncMock(return_value=False))
    ticks = iter([0, 16])
    monkeypatch.setattr(
        streaming, "time", SimpleNamespace(monotonic=lambda: next(ticks))
    )
    closed = False

    async def fake_stream(config, messages, client, *args):
        nonlocal closed
        try:
            yield "must not appear"
        finally:
            closed = True

    monkeypatch.setattr(streaming, "stream_text", fake_stream)
    request = SimpleNamespace(
        app=SimpleNamespace(
            state=SimpleNamespace(
                assistant_runtime=SimpleNamespace(redis=None, http=None)
            )
        ),
        headers={"authorization": "Bearer synthetic"},
        is_disconnected=AsyncMock(return_value=False),
    )
    response = await router.chat(
        request, ChatRequest(messages=[{"role": "user", "content": "Hi"}])
    )
    frames = [frame async for frame in response.body_iterator]
    assert any("temporarily unavailable" in frame for frame in frames)
    assert all(
        "must not appear" not in frame and "event: done" not in frame
        for frame in frames
    )
    assert closed
    streaming.admission.release.assert_awaited_once()


@pytest.mark.asyncio
async def test_missing_bearer_is_rejected():
    request = SimpleNamespace(headers={})
    with pytest.raises(HTTPException) as exc:
        await router.chat(
            request, ChatRequest(messages=[{"role": "user", "content": "Hi"}])
        )
    assert exc.value.status_code == 401


@pytest.mark.asyncio
async def test_closing_stream_releases_provider_and_active_guard(monkeypatch):
    user_id = uuid.uuid4()
    monkeypatch.setattr(
        router,
        "get_settings",
        lambda: get_settings().model_copy(
            update={"vimo_openai_api_key": SecretStr("synthetic")}
        ),
    )
    monkeypatch.setattr(router, "get_session_factory", lambda: lambda: FakeSession())
    monkeypatch.setattr(
        router, "get_current_user", AsyncMock(return_value=SimpleNamespace(id=user_id))
    )
    closed = False

    async def fake_stream(config, messages, client, *args):
        nonlocal closed
        try:
            yield "partial"
            await asyncio.Event().wait()
        finally:
            closed = True

    monkeypatch.setattr(streaming, "stream_text", fake_stream)
    request = SimpleNamespace(
        app=SimpleNamespace(
            state=SimpleNamespace(
                assistant_runtime=SimpleNamespace(redis=None, http=None)
            )
        ),
        headers={"authorization": "Bearer synthetic"},
        is_disconnected=AsyncMock(return_value=False),
    )
    response = await router.chat(
        request, ChatRequest(messages=[{"role": "user", "content": "Hi"}])
    )
    iterator = response.body_iterator
    assert (await anext(iterator)).startswith("event: start")
    assert (await anext(iterator)).startswith("event: delta")
    await iterator.aclose()
    assert closed
    streaming.admission.release.assert_awaited()


@pytest.mark.asyncio
async def test_changed_settings_stop_an_active_stream(monkeypatch):
    user_id = uuid.uuid4()
    calls = 0

    class ChangingSession(FakeSession):
        async def get(self, *args, **kwargs):
            nonlocal calls
            if args[0] is AssistantCredential:
                return None
            calls += 1
            return SimpleNamespace(
                enabled=True, provider="openai", model="test-model", version=calls
            )

    monkeypatch.setattr(
        router,
        "get_settings",
        lambda: get_settings().model_copy(
            update={"vimo_openai_api_key": SecretStr("synthetic")}
        ),
    )
    monkeypatch.setattr(
        router, "get_session_factory", lambda: lambda: ChangingSession()
    )
    monkeypatch.setattr(
        streaming, "get_session_factory", lambda: lambda: ChangingSession()
    )
    monkeypatch.setattr(
        router, "get_current_user", AsyncMock(return_value=SimpleNamespace(id=user_id))
    )
    monkeypatch.setattr(
        streaming,
        "get_current_user",
        AsyncMock(return_value=SimpleNamespace(id=user_id)),
    )
    ticks = iter([0, 16])
    monkeypatch.setattr(
        streaming, "time", SimpleNamespace(monotonic=lambda: next(ticks))
    )

    async def fake_stream(config, messages, client, *args):
        yield "must not be sent"

    monkeypatch.setattr(streaming, "stream_text", fake_stream)
    request = SimpleNamespace(
        app=SimpleNamespace(
            state=SimpleNamespace(
                assistant_runtime=SimpleNamespace(redis=None, http=None)
            )
        ),
        headers={"authorization": "Bearer synthetic"},
        is_disconnected=AsyncMock(return_value=False),
    )
    response = await router.chat(
        request, ChatRequest(messages=[{"role": "user", "content": "Hi"}])
    )
    frames = [frame async for frame in response.body_iterator]
    assert any("settings changed" in frame for frame in frames)
    assert not any(
        "must not be sent" in frame or "event: done" in frame for frame in frames
    )
    streaming.admission.release.assert_awaited()
