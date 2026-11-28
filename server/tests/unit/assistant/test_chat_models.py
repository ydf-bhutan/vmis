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
