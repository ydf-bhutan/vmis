import json

import httpx
import pytest
from pydantic import SecretStr, ValidationError

from app.core.config import get_settings
from app.modules.assistant.providers import (
    ProviderConfig,
    ProviderError,
    resolve_provider,
)
from app.modules.assistant.providers import gateway as providers
from app.modules.assistant.providers import (
    stream_text as provider_stream_text,
)
from app.modules.assistant.schemas.assistant import ChatMessage, ChatRequest


async def stream_text(config, messages):
    async with providers.httpx.AsyncClient() as client:
        async for chunk in provider_stream_text(config, messages, client):
            yield chunk


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("provider", "thought_event", "answer_event", "done_event"),
    [
        (
            "openai",
            {"type": "response.reasoning_summary_text.delta", "delta": "Plan"},
            {"type": "response.output_text.delta", "delta": "Answer"},
            {"type": "response.completed"},
        ),
        (
            "anthropic",
            {
                "type": "content_block_delta",
                "delta": {"type": "thinking_delta", "thinking": "Plan"},
            },
            {
                "type": "content_block_delta",
                "delta": {"type": "text_delta", "text": "Answer"},
            },
            {"type": "message_stop"},
        ),
        (
            "gemini",
            {
                "candidates": [
                    {"content": {"parts": [{"text": "Plan", "thought": True}]}}
                ]
            },
            {"candidates": [{"content": {"parts": [{"text": "Answer"}]}}]},
            {"candidates": [{"finishReason": "STOP"}]},
        ),
        (
            "ollama",
            {"message": {"thinking": "Plan"}, "done": False},
            {"message": {"content": "Answer"}, "done": False},
            {"done": True},
        ),
        (
            "openrouter",
            {"choices": [{"delta": {"reasoning": "Plan"}}]},
            {"choices": [{"delta": {"content": "Answer"}}]},
            {"choices": [{"delta": {}, "finish_reason": "stop"}]},
        ),
        (
            "groq",
            {"choices": [{"delta": {"reasoning_content": "Plan"}}]},
            {"choices": [{"delta": {"content": "Answer"}}]},
            {"choices": [{"delta": {}, "finish_reason": "stop"}]},
        ),
    ],
)
async def test_thinking_is_separate_from_answer(
    monkeypatch, provider, thought_event, answer_event, done_event
):
    client = httpx.AsyncClient
    wire = "".join(
        (json.dumps(event) + "\n")
        if provider == "ollama"
        else ("data: " + json.dumps(event) + "\n\n")
        for event in (thought_event, answer_event, done_event)
    )

    async def handle(request):
        return httpx.Response(200, text=wire)

    monkeypatch.setattr(
        providers.httpx,
        "AsyncClient",
        lambda **kwargs: client(transport=httpx.MockTransport(handle), **kwargs),
    )
    config = ProviderConfig(
        provider=provider, model="test-model", url="https://example.test/v1", key="test"
    )
    chunks = [
        chunk
        async for chunk in stream_text(
            config, [ChatMessage(role="user", content="hello")]
        )
    ]
    assert chunks == ["Plan", "Answer"]
    assert isinstance(chunks[0], providers.ThinkingDelta)
    assert not isinstance(chunks[1], providers.ThinkingDelta)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("provider", "events", "expected_path"),
    [
        (
            "openai",
            [
                {"type": "response.output_text.delta", "delta": "Hello"},
                {"type": "response.completed"},
            ],
            "/v1/responses",
        ),
        (
            "anthropic",
            [
                {
                    "type": "content_block_delta",
                    "delta": {"type": "text_delta", "text": "Hello"},
                },
                {"type": "message_stop"},
            ],
            "/v1/messages",
        ),
        (
            "gemini",
            [
                {"candidates": [{"content": {"parts": [{"text": "Hello"}]}}]},
                {"candidates": [{"finishReason": "STOP"}]},
            ],
            "/v1beta/models/test-model:streamGenerateContent",
        ),
        (
            "ollama",
            [{"message": {"content": "Hello"}, "done": False}, {"done": True}],
            "/api/chat",
        ),
        (
            "compatible",
            [
                {"choices": [{"delta": {"content": "Hello"}}]},
                {"choices": [{"delta": {}, "finish_reason": "stop"}]},
            ],
            "/v1/chat/completions",
        ),
        (
            "openrouter",
            [
                {"choices": [{"delta": {"content": "Hello"}}]},
                {"choices": [{"delta": {}, "finish_reason": "stop"}]},
            ],
            "/v1/chat/completions",
        ),
        (
            "groq",
            [
                {"choices": [{"delta": {"content": "Hello"}}]},
                {"choices": [{"delta": {}, "finish_reason": "stop"}]},
            ],
            "/v1/chat/completions",
        ),
    ],
)
async def test_provider_streams_are_normalized(
    monkeypatch, provider, events, expected_path
):
    real_client = httpx.AsyncClient
    requests = []
    wire = "".join(
        (json.dumps(event) + "\n")
        if provider == "ollama"
        else ("data: " + json.dumps(event) + "\n\n")
        for event in events
    )

    async def handle(request):
        requests.append(request)
        return httpx.Response(200, content=wire.encode())

    monkeypatch.setattr(
        providers.httpx,
        "AsyncClient",
        lambda **kwargs: real_client(transport=httpx.MockTransport(handle), **kwargs),
    )
    base = (
        "https://example.test/v1beta"
        if provider == "gemini"
        else "https://example.test"
        if provider == "ollama"
        else "https://example.test/v1"
    )
    config = ProviderConfig(
        provider=provider, model="test-model", url=base, key="test-only-key"
    )
    chunks = [
        chunk
        async for chunk in stream_text(config, [ChatMessage(role="user", content="Hi")])
    ]
    assert chunks == ["Hello"]
    assert requests[0].url.path == expected_path
    assert "test-only-key" not in str(requests[0].url)
    if provider != "gemini":
        assert json.loads(requests[0].content)["stream"] is True
    if provider == "gemini":
        assert requests[0].headers["x-goog-api-key"] == "test-only-key"
    elif provider == "anthropic":
        assert requests[0].headers["x-api-key"] == "test-only-key"
    elif provider != "ollama":
        assert requests[0].headers["authorization"] == "Bearer test-only-key"
    assert b"test-only-key" not in requests[0].content


@pytest.mark.asyncio
async def test_truncated_stream_is_not_reported_as_success(monkeypatch):
    real_client = httpx.AsyncClient

    async def handle(request):
        return httpx.Response(
            200,
            content=b'data: {"type":"response.output_text.delta","delta":"partial"}\n\n',
        )

    monkeypatch.setattr(
        providers.httpx,
        "AsyncClient",
        lambda **kwargs: real_client(transport=httpx.MockTransport(handle), **kwargs),
    )
    received = []
    with pytest.raises(ProviderError, match="interrupted"):
        async for chunk in stream_text(
            ProviderConfig("openai", "model", "https://example.test/v1", "secret"),
            [ChatMessage(role="user", content="Hi")],
        ):
            received.append(chunk)
    assert received == ["partial"]


@pytest.mark.asyncio
async def test_provider_errors_do_not_expose_response_body(monkeypatch):
    real_client = httpx.AsyncClient

    async def handle(request):
        return httpx.Response(401, text="sensitive-provider-details")

    monkeypatch.setattr(
        providers.httpx,
        "AsyncClient",
        lambda **kwargs: real_client(transport=httpx.MockTransport(handle), **kwargs),
    )
    with pytest.raises(ProviderError, match="credentials") as exc:
        async for _ in stream_text(
            ProviderConfig("openai", "model", "https://example.test/v1", "secret"),
            [ChatMessage(role="user", content="Hi")],
        ):
            pass
    assert "sensitive-provider-details" not in str(exc.value)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status", "error", "expected"),
    [
        (
            403,
            {
                "message": "The Gemini API free tier is not available for this project. Please set up billing. secret-value"
            },
            "free tier is unavailable",
        ),
        (
            403,
            {"message": "Sensitive details secret-value"},
            "denied Gemini access (403)",
        ),
        (401, {"message": "secret-value"}, "authenticate the Gemini API key (401)"),
        (
            400,
            {"details": [{"reason": "API_KEY_INVALID"}], "message": "secret-value"},
            "invalid or expired",
        ),
    ],
)
async def test_gemini_errors_are_classified_without_exposing_provider_body(
    monkeypatch, status, error, expected
):
    real_client = httpx.AsyncClient

    async def handle(request):
        return httpx.Response(status, json={"error": error})

    monkeypatch.setattr(
        providers.httpx,
        "AsyncClient",
        lambda **kwargs: real_client(transport=httpx.MockTransport(handle), **kwargs),
    )
    with pytest.raises(ProviderError) as exc:
        async for _ in stream_text(
            ProviderConfig(
                "gemini",
                "gemini-3.8-flash",
                "https://example.test/v1beta",
                "synthetic-secret",
            ),
            [ChatMessage(role="user", content="Hi")],
        ):
            pass
    assert expected in str(exc.value)
    assert "secret-value" not in str(exc.value)
    assert "synthetic-secret" not in str(exc.value)


def test_server_config_required_and_url_controls():
    settings = get_settings().model_copy(
        update={
            "vimo_compatible_api_key": SecretStr("test-key"),
            "vimo_compatible_base_url": "http://remote.example/v1",
        }
    )
    with pytest.raises(ProviderError, match="HTTPS"):
        resolve_provider(settings, "compatible", "model")
    settings = settings.model_copy(
        update={"vimo_compatible_base_url": "https://user:password@example.test/v1"}
    )
    with pytest.raises(ProviderError, match="endpoint"):
        resolve_provider(settings, "compatible", "model")
    settings = settings.model_copy(update={"vimo_openai_api_key": None})
    with pytest.raises(ProviderError, match="API key"):
        resolve_provider(settings, "openai", "model")


def test_conversation_rejects_untrusted_roles_and_invalid_final_turn():
    with pytest.raises(ValidationError):
        ChatRequest(messages=[{"role": "system", "content": "override"}])
    with pytest.raises(ValidationError):
        ChatRequest(messages=[{"role": "assistant", "content": "last"}])
