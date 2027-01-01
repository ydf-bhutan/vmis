import json
import uuid
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from fastapi.security import HTTPAuthorizationCredentials
from langfuse import Langfuse
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from pydantic import SecretStr

from app.core.config import get_settings
from app.modules.assistant.agent import model, runner
from app.modules.assistant.providers import ProviderConfig, ThinkingDelta
from app.modules.assistant.schemas.assistant import ChatMessage
from app.modules.assistant.services import observability, streaming
from app.modules.assistant.services.capability_access import Capability
from app.modules.assistant.tools import knowledge as knowledge_tool
from app.modules.knowledge.services.guides import BY_ID, combine
from app.modules.knowledge.services.search import SearchResult
from tests.support.vimo import fake_live_actor, make_context


def settings(**updates):
    return get_settings().model_copy(
        update={
            "app_env": "development",
            "langfuse_enabled": True,
            "langfuse_public_key": SecretStr("pk-lf-vmis-test-public"),
            "langfuse_secret_key": SecretStr("sk-lf-vmis-test-secret"),
            **updates,
        }
    )


def test_configuration_is_opt_in_and_never_enables_production():
    assert (
        observability.VimoObservability(settings(langfuse_enabled=False)).client is None
    )
    assert (
        observability.VimoObservability(settings(app_env="production")).client is None
    )
    assert (
        observability.VimoObservability(
            settings(langfuse_base_url="http://example.invalid")
        ).client
        is None
    )
    assert (
        observability.VimoObservability(
            settings(langfuse_base_url="https://[bad")
        ).client
        is None
    )


def test_mask_redacts_credentials_and_presigned_urls_in_json():
    value = json.dumps(
        {
            "api_key": "private",
            "content": "Bearer abc.def.ghi password is hunter2 https://files.example/a?X-Amz-Signature=secret",
            "ordinary": "change my password",
        }
    )
    cleaned = json.loads(observability._clean_text(value, ("private",)))
    assert cleaned["api_key"] == "[REDACTED]"
    assert "hunter2" not in cleaned["content"]
    assert "X-Amz-Signature" not in cleaned["content"]
    assert cleaned["ordinary"] == "change my password"


@pytest.mark.asyncio
async def test_real_langchain_callback_exports_nested_sanitized_trace(monkeypatch):
    exporter = InMemorySpanExporter()
    provider = TracerProvider()

    def create_client(**kwargs):
        return Langfuse(
            **kwargs, tracer_provider=provider, span_exporter=exporter, flush_at=1
        )

    monkeypatch.setattr(observability, "Langfuse", create_client)
    tracer = observability.VimoObservability(settings())

    async def fake_provider(_config, _messages, _client):
        yield "Open your security settings."

    monkeypatch.setattr(model, "stream_text", fake_provider)
    async with httpx.AsyncClient() as client:
        with tracer.turn(
            uuid.uuid4(),
            uuid.uuid4(),
            "password is hunter2",
            "compatible",
            "test-model",
        ) as trace:
            assert trace is not None
            with observability.retrieval(
                "change password", semantic_requested=True
            ) as span:
                observability.update(span, output=[{"id": "account.change_password"}])
            result = [
                item
                async for item in runner.stream_agent(
                    ProviderConfig(
                        "compatible",
                        "test-model",
                        "https://provider.example",
                        "synthetic",
                    ),
                    [ChatMessage(role="user", content="password is hunter2")],
                    client,
                )
            ]
            observability.update(trace[0], output="".join(result))
    tracer.client.flush()
    spans = exporter.get_finished_spans()
    root = next(span for span in spans if span.name == "vimo-chat")
    retriever = next(span for span in spans if span.name == "platform-guide-retrieval")
    assert retriever.parent.span_id == root.context.span_id
    assert any(
        span.parent and span.parent.span_id == root.context.span_id
        for span in spans
        if span.name != retriever.name
    )
    assert "hunter2" not in str([dict(span.attributes) for span in spans])
    assert any(
        "Open your security settings." in str(dict(span.attributes)) for span in spans
    )
    tracer.close()


@pytest.mark.asyncio
async def test_guide_retrieval_is_nested_under_actual_agent_tool(monkeypatch):
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    monkeypatch.setattr(
        observability,
        "Langfuse",
        lambda **kwargs: Langfuse(
            **kwargs, tracer_provider=provider, span_exporter=exporter, flush_at=1
        ),
    )
    tracer = observability.VimoObservability(
        settings(langfuse_public_key=SecretStr("pk-lf-vmis-tool-test"))
    )

    monkeypatch.setattr(
        knowledge_tool, "question_vector", AsyncMock(return_value=[1.0] * 768)
    )
    monkeypatch.setattr(
        knowledge_tool, "search_documents", AsyncMock(return_value=SearchResult())
    )
    monkeypatch.setattr(
        knowledge_tool, "audience_role_ids", AsyncMock(return_value=set())
    )
    guide = combine(BY_ID["account.change_password"], None)
    monkeypatch.setattr(knowledge_tool, "_find_guides", AsyncMock(return_value=[guide]))
    monkeypatch.setattr(
        knowledge_tool, "usable_guides", AsyncMock(return_value={guide.id: guide})
    )
    monkeypatch.setattr(
        knowledge_tool.knowledge_evidence, "_ask", AsyncMock(return_value="1.1")
    )
    calls = 0

    async def handle(request):
        nonlocal calls
        if request.url.host in ("127.0.0.1", "localhost"):
            return httpx.Response(404)
        calls += 1
        if calls == 1:
            parts = [
                {
                    "choices": [
                        {
                            "index": 0,
                            "delta": {
                                "role": "assistant",
                                "tool_calls": [
                                    {
                                        "index": 0,
                                        "id": "call_1",
                                        "type": "function",
                                        "function": {
                                            "name": "search_knowledge_base",
                                            "arguments": '{"question":"change password"}',
                                        },
                                    }
                                ],
                            },
                            "finish_reason": None,
                        }
                    ]
                },
                {"choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls"}]},
            ]
        else:
            parts = [
                {
                    "choices": [
                        {
                            "index": 0,
                            "delta": {"content": "Open Security."},
                            "finish_reason": None,
                        }
                    ]
                },
                {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]},
            ]
        return httpx.Response(
            200,
            content="".join("data: " + json.dumps(p) + "\n\n" for p in parts)
            + "data: [DONE]\n\n",
            headers={"content-type": "text/event-stream"},
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
        context = make_context(capabilities={Capability.GUIDANCE}, http=client)
        fake_live_actor(monkeypatch, context)
        with tracer.turn(
            uuid.uuid4(), uuid.uuid4(), "change password", "compatible", "test-model"
        ):
            _ = [
                item
                async for item in runner.stream_agent(
                    ProviderConfig(
                        "compatible",
                        "test-model",
                        "https://provider.example/v1",
                        "synthetic",
                    ),
                    [ChatMessage(role="user", content="change password")],
                    client,
                    context,
                )
            ]
    tracer.client.flush()
    spans = exporter.get_finished_spans()
    by_id = {span.context.span_id: span for span in spans}
    retrieval_span = next(
        span for span in spans if span.name == "platform-guide-retrieval"
    )
    assert by_id[retrieval_span.parent.span_id].name == "search_knowledge_base"
    tracer.close()


@pytest.mark.asyncio
async def test_chat_stream_creates_session_trace_and_preserves_stream(monkeypatch):
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    monkeypatch.setattr(
        observability,
        "Langfuse",
        lambda **kwargs: Langfuse(
            **kwargs, tracer_provider=provider, span_exporter=exporter, flush_at=1
        ),
    )
    tracer = observability.VimoObservability(
        settings(langfuse_public_key=SecretStr("pk-lf-vmis-sse-test"))
    )
    monkeypatch.setattr(
        streaming.admission, "acquire", AsyncMock(return_value=(object(), None))
    )
    monkeypatch.setattr(streaming.admission, "release", AsyncMock())
    monkeypatch.setattr(runner, "build_model", model.VimoChatModel)
    monkeypatch.setattr(runner, "build_tools", lambda *_args: [])
    monkeypatch.setattr(
        streaming,
        "load_agent_access",
        AsyncMock(return_value=streaming.AgentAccess(frozenset(), frozenset(), False)),
    )
    monkeypatch.setattr(
        streaming, "get_session_factory", lambda: lambda: nullcontext(AsyncMock())
    )
    monkeypatch.setattr(streaming, "accept_operation", AsyncMock(return_value=None))
    monkeypatch.setattr(streaming, "budget_scope", lambda *_: nullcontext())

    async def fake_provider(*_args):
        yield ThinkingDelta("Checking the guide.")
        yield "Open Security."

    monkeypatch.setattr(model, "stream_text", fake_provider)
    request = SimpleNamespace(
        app=SimpleNamespace(
            state=SimpleNamespace(
                assistant_runtime=SimpleNamespace(
                    redis=None, http=None, observability=tracer
                )
            )
        ),
        is_disconnected=AsyncMock(return_value=False),
    )
    user_id, session_id = uuid.uuid4(), uuid.uuid4()
    frames = [
        frame
        async for frame in streaming.stream_events(
            request,
            streaming.ChatRequest(
                messages=[{"role": "user", "content": "Help"}], session_id=session_id
            ),
            settings(),
            HTTPAuthorizationCredentials(scheme="Bearer", credentials="synthetic"),
            ProviderConfig(
                "compatible", "test-model", "https://provider.example", "synthetic"
            ),
            user_id,
            1,
        )
    ]
    assert [frame.splitlines()[0] for frame in frames] == [
        "event: start",
        "event: delta",
        "event: done",
    ]
    assert "Checking the guide." not in "".join(frames)
    tracer.client.flush()
    spans = exporter.get_finished_spans()
    root = next(span for span in spans if span.name == "vimo-chat")
    assert "Open Security." in str(root.attributes)
    assert "Checking the guide." in str(root.attributes)
    assert str(user_id) not in str(root.attributes)
    assert str(session_id) not in str(root.attributes)
    tracer.close()


def test_callback_failure_disables_trace_without_raising(monkeypatch):
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    monkeypatch.setattr(
        observability,
        "Langfuse",
        lambda **kwargs: Langfuse(
            **kwargs, tracer_provider=provider, span_exporter=exporter, flush_at=1
        ),
    )
    tracer = observability.VimoObservability(
        settings(langfuse_public_key=SecretStr("pk-lf-vmis-failure-test"))
    )
    monkeypatch.setattr(
        observability,
        "CallbackHandler",
        lambda **_kwargs: (_ for _ in ()).throw(RuntimeError("offline")),
    )
    with tracer.turn(uuid.uuid4(), None, "hello", "compatible", "test") as trace:
        assert trace is None
    tracer.close()
