import asyncio
import json

import httpx
import pytest
from langsmith import get_tracing_context

from app.modules.assistant.agent import model, runner
from app.modules.assistant.providers import ProviderConfig, ThinkingDelta
from app.modules.assistant.schemas.assistant import ChatMessage


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("provider", "events"),
    [
        (
            "openai",
            [
                {"type": "response.output_text.delta", "delta": "hello"},
                {"type": "response.completed"},
            ],
        ),
        (
            "anthropic",
            [
                {
                    "type": "content_block_delta",
                    "delta": {"type": "text_delta", "text": "hello"},
                },
                {"type": "message_stop"},
            ],
        ),
        (
            "gemini",
            [
                {"candidates": [{"content": {"parts": [{"text": "hello"}]}}]},
                {"candidates": [{"finishReason": "STOP"}]},
            ],
        ),
        ("ollama", [{"message": {"content": "hello"}, "done": False}, {"done": True}]),
        (
            "openrouter",
            [
                {"choices": [{"delta": {"content": "hello"}}]},
                {"choices": [{"delta": {}, "finish_reason": "stop"}]},
            ],
        ),
        (
            "groq",
            [
                {"choices": [{"delta": {"content": "hello"}}]},
                {"choices": [{"delta": {}, "finish_reason": "stop"}]},
            ],
        ),
        (
            "compatible",
            [
                {"choices": [{"delta": {"content": "hello"}}]},
                {"choices": [{"delta": {}, "finish_reason": "stop"}]},
            ],
        ),
    ],
)
async def test_graph_uses_existing_provider_protocols(provider, events):
    wire = "".join(
        (json.dumps(event) + "\n")
        if provider == "ollama"
        else ("data: " + json.dumps(event) + "\n\n")
        for event in events
    )
    requests = []

    async def handle(request):
        requests.append(request)
        return httpx.Response(200, content=wire.encode())

    async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
        chunks = [
            chunk
            async for chunk in runner.stream_agent(
                ProviderConfig(
                    provider, "test-model", "https://provider.example/v1", "synthetic"
                ),
                [ChatMessage(role="user", content="hello")],
                client,
            )
        ]
    assert chunks == ["hello"]
    assert len(requests) == 1


@pytest.mark.asyncio
async def test_graph_streams_reasoning_and_answer_and_preserves_history(monkeypatch):
    seen = []
    monkeypatch.setenv("LANGSMITH_TRACING", "true")

    async def fake_stream(config, turns, client):
        assert get_tracing_context()["enabled"] is False
        seen.extend((turn.role, turn.content) for turn in turns)
        yield ThinkingDelta("thinking")
        yield "hello"
        yield " world"

    monkeypatch.setattr(model, "stream_text", fake_stream)
    async with httpx.AsyncClient() as client:
        results = [
            chunk
            async for chunk in runner.stream_agent(
                ProviderConfig("openai", "model", "https://example.test", "synthetic"),
                [
                    ChatMessage(role="user", content="first"),
                    ChatMessage(role="assistant", content="earlier"),
                    ChatMessage(role="user", content="next"),
                ],
                client,
            )
        ]
    assert results == ["thinking", "hello", " world"]
    assert isinstance(results[0], ThinkingDelta)
    assert seen == [("user", "first"), ("assistant", "earlier"), ("user", "next")]


@pytest.mark.asyncio
async def test_graph_propagates_sanitized_provider_errors(monkeypatch):
    from app.modules.assistant.providers import ProviderError

    async def fake_stream(config, turns, client):
        yield "partial"
        raise ProviderError("Provider unavailable")

    monkeypatch.setattr(model, "stream_text", fake_stream)
    async with httpx.AsyncClient() as client:
        stream = runner.stream_agent(
            ProviderConfig("openai", "model", "https://example.test", "synthetic"),
            [ChatMessage(role="user", content="hello")],
            client,
        )
        assert await anext(stream) == "partial"
        with pytest.raises(ProviderError, match="Provider unavailable"):
            await anext(stream)


@pytest.mark.asyncio
async def test_graph_cancellation_closes_provider(monkeypatch):
    closed = asyncio.Event()

    async def fake_stream(config, turns, client):
        try:
            yield "first"
            await asyncio.Event().wait()
        finally:
            closed.set()

    monkeypatch.setattr(model, "stream_text", fake_stream)
    async with httpx.AsyncClient() as client:
        stream = runner.stream_agent(
            ProviderConfig("openai", "model", "https://example.test", "synthetic"),
            [ChatMessage(role="user", content="hello")],
            client,
        )
        assert await anext(stream) == "first"
        await stream.aclose()
    await asyncio.wait_for(closed.wait(), 1)


@pytest.mark.asyncio
async def test_provider_credentials_are_not_serialized():
    async with httpx.AsyncClient() as client:
        provider = ProviderConfig(
            "openai", "model", "https://example.test", "synthetic-secret"
        )
        assert "synthetic-secret" not in repr(provider)
        instance = model.VimoChatModel(provider, client)
        assert "synthetic-secret" not in repr(instance)
        assert "synthetic-secret" not in instance.model_dump_json()
