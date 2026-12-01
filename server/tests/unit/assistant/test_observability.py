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
from app.modules.assistant.agent import model, runner, tools
from app.modules.assistant.providers import ProviderConfig, ThinkingDelta
from app.modules.assistant.schemas import ChatMessage
from app.modules.assistant.services import observability, streaming
from app.modules.onboarding.services.common import WorkflowActor
from app.modules.volunteer_shortlists import agent as shortlist_agent
from app.modules.volunteer_shortlists.intent import CriteriaDraft, IntentRequest
from app.modules.volunteer_shortlists.schemas import SelectionCriteria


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
@pytest.mark.parametrize(
    ("prompt", "proposal", "expected_capacity", "expected_extra"),
    [
        ("also add maximum age limit tp 24", {"max_age": 24}, 3, {"max_age": "24"}),
        ("can you select 4 instead", {"capacity": 4}, 4, {}),
        ("Could you pick four volunteers instead?", {"capacity": 4}, 4, {}),
    ],
)
async def test_shortlist_followup_preserves_draft_and_exports_only_safe_spans(
    monkeypatch,
    prompt,
    proposal,
    expected_capacity,
    expected_extra,
):
    exporter = InMemorySpanExporter()
    monkeypatch.setattr(
        observability,
        "Langfuse",
        lambda **kwargs: Langfuse(
            **kwargs,
            tracer_provider=TracerProvider(),
            span_exporter=exporter,
            flush_at=1,
        ),
    )
    config = settings(
        app_env="production",
        langfuse_enabled=False,
        langfuse_shortlist_enabled=True,
        langfuse_public_key=SecretStr(f"pk-lf-vmis-shortlist-test-{uuid.uuid4().hex}"),
    )
    tracer = observability.VimoObservability(config)
    with tracer.turn(uuid.uuid4(), None, "private general chat", "", "") as trace:
        assert trace is None
    skill = uuid.uuid4()
    actor = WorkflowActor(
        uuid.uuid4(), frozenset({"skills.read", "hours.read"}), frozenset(), True
    )
    provider = ProviderConfig("ollama", "test-model", "http://localhost:11434", None)
    monkeypatch.setattr(
        shortlist_agent, "active_provider", AsyncMock(return_value=(provider, None))
    )
    monkeypatch.setattr(
        shortlist_agent.admission, "provider_slot", lambda *_: nullcontext()
    )
    monkeypatch.setattr(
        shortlist_agent.selection,
        "criteria_labels",
        AsyncMock(
            return_value={
                "skill_id": "PrivateCatalogName",
                "min_hours": "20",
                **expected_extra,
            }
        ),
    )

    def handle(request):
        assert json.loads(request.content)["messages"][-1]["content"] == prompt
        assert "PrivateCatalogName" not in request.content.decode()
        assert str(skill) not in request.content.decode()
        return httpx.Response(
            200,
            content="\n".join(
                json.dumps(part)
                for part in [
                    {
                        "message": {
                            "content": json.dumps({"outcome": "match", **proposal})
                        }
                    },
                    {"done": True, "prompt_eval_count": 18, "eval_count": 7},
                ]
            ),
        )

    try:
        db = AsyncMock()
        db.execute.return_value = SimpleNamespace(all=list)
        async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
            result = await shortlist_agent.run_turn(
                shortlist_agent.Context(
                    db,
                    actor,
                    "volunteer",
                    config,
                    SimpleNamespace(observability=tracer, http=client, redis=None),
                ),
                uuid.uuid4(),
                IntentRequest(
                    request=prompt,
                    conversational=True,
                    draft=CriteriaDraft(
                        criteria=SelectionCriteria(skill_id=skill, min_hours=20),
                        method="draw",
                        capacity=3,
                    ),
                ),
            )
        assert result.outcome == "match"
        assert (result.skill_id, result.min_hours, result.capacity) == (
            skill,
            "20",
            expected_capacity,
        )
        assert result.method == "ranked"
        assert not result.needs_input
        assert result.additional_criteria == expected_extra
        tracer.client.flush()
        spans = {span.name: span for span in exporter.get_finished_spans()}
        root = spans["vimo-shortlist-turn"]
        generation = spans["interpret-shortlist-criteria"]
        assert generation.parent.span_id == root.context.span_id
        assert "test-model" in str(generation.attributes)
        assert "18" in str(generation.attributes) and "7" in str(generation.attributes)
        exported = str([dict(span.attributes) for span in spans.values()])
        for private in (
            prompt,
            "maximum age",
            "PrivateCatalogName",
            str(skill),
            str(actor.user_id),
            "private general chat",
        ):
            assert private not in exported
    finally:
        tracer.close()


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

    class Session:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_):
            pass

    monkeypatch.setattr(tools, "get_session_factory", lambda: lambda: Session())
    monkeypatch.setattr(
        tools,
        "get_current_user",
        AsyncMock(return_value=SimpleNamespace(id=uuid.uuid4())),
    )
    monkeypatch.setattr(
        tools, "get_user_permission_codes", AsyncMock(return_value=set())
    )
    monkeypatch.setattr(tools, "require_capability", AsyncMock())
    monkeypatch.setattr(
        tools.embeddings, "embed", AsyncMock(return_value=[[1.0] * 768])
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
                                            "name": "search_platform_guides",
                                            "arguments": '{"query":"change password"}',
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
                    HTTPAuthorizationCredentials(
                        scheme="Bearer", credentials="synthetic"
                    ),
                    settings(),
                )
            ]
    tracer.client.flush()
    spans = exporter.get_finished_spans()
    by_id = {span.context.span_id: span for span in spans}
    retrieval_span = next(
        span for span in spans if span.name == "platform-guide-retrieval"
    )
    assert by_id[retrieval_span.parent.span_id].name == "search_platform_guides"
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
    monkeypatch.setattr(runner, "create_capability_tools", lambda *_args: [])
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
        "event: thinking",
        "event: delta",
        "event: done",
    ]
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
