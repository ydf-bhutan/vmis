import json

import httpx
import pytest

from app.modules.assistant.agent.chat_models import build_model, close_model
from app.modules.assistant.providers import ProviderConfig


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "provider",
    ["openai", "anthropic", "gemini", "ollama", "groq", "openrouter", "compatible"],
)
async def test_tool_capable_provider_constructs_and_closes(provider):
    async with httpx.AsyncClient(follow_redirects=False, trust_env=False) as client:
        config = ProviderConfig(
            provider, "test-model", "https://provider.example/v1", "synthetic"
        )
        model = build_model(config, client)
        assert model is not None
        await close_model(model)
        assert not client.is_closed


@pytest.mark.asyncio
async def test_qwen35_requests_and_streams_ollama_reasoning():
    requests = []

    async def handle(request):
        requests.append(json.loads(request.content))
        events = [
            {"message": {"role": "assistant", "thinking": "Planning"}, "done": False},
            {"message": {"role": "assistant", "content": "Answer"}, "done": False},
            {"message": {"role": "assistant", "content": ""}, "done": True},
        ]
        return httpx.Response(200, content="\n".join(map(json.dumps, events)))

    async with httpx.AsyncClient() as client:
        model = build_model(
            ProviderConfig("ollama", "qwen3.5:4b", "http://localhost:11434", None),
            client,
        )
        await model._async_client._client.aclose()
        model._async_client._client = httpx.AsyncClient(
            transport=httpx.MockTransport(handle), base_url="http://localhost:11434"
        )
        try:
            chunks = [chunk async for chunk in model.astream("Hello")]
        finally:
            await close_model(model)

    assert requests[0]["think"] is True
    blocks = [block for chunk in chunks for block in chunk.content_blocks]
    assert any(
        block.get("type") == "reasoning" and block.get("reasoning") == "Planning"
        for block in blocks
    )
    assert any(
        block.get("type") == "text" and block.get("text") == "Answer"
        for block in blocks
    )
