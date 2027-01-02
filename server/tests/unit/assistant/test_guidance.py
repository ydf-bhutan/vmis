import json
from pathlib import Path
from urllib.parse import urlsplit

import httpx
import pytest
from pydantic import SecretStr

from app.core.config import get_settings
from app.modules.assistant.guidance import embeddings, install_model, qdrant
from app.modules.assistant.guidance.catalog import GUIDES, ROUTES


def test_guide_links_point_to_existing_pages():
    app_dir = Path(__file__).resolve().parents[4] / "client" / "app"
    assert len({guide.id for guide in GUIDES}) == len(GUIDES)
    for guide in GUIDES:
        route = urlsplit(ROUTES[guide.route_key])
        assert not route.scheme and not route.netloc and route.path.startswith("/")
        assert (app_dir / route.path.lstrip("/") / "page.tsx").is_file(), guide.id


@pytest.mark.asyncio
async def test_embedding_uses_prefix_and_rejects_invalid_vectors():
    payloads = []

    def handle(request):
        payloads.append(json.loads(request.content))
        return httpx.Response(200, json={"embeddings": [[1.0] * 768]})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
        vectors = await embeddings.embed(
            client, get_settings(), ["update my photo"], query=True
        )
    assert len(vectors[0]) == 768
    assert payloads[0]["input"] == ["search_query: update my photo"]
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda _: httpx.Response(200, json={"embeddings": [[1.0]]})
        )
    ) as client:
        with pytest.raises(embeddings.EmbeddingUnavailable):
            await embeddings.embed(client, get_settings(), ["profile"], query=True)


def test_remote_qdrant_requires_tls_and_key():
    settings = get_settings().model_copy(
        update={"vimo_qdrant_url": "http://example.org:6333"}
    )
    with pytest.raises(qdrant.QdrantUnavailable):
        qdrant.endpoint(settings)
    settings = settings.model_copy(
        update={
            "vimo_qdrant_url": "https://example.org",
            "vimo_qdrant_api_key": SecretStr("test-key"),
        }
    )
    assert qdrant.endpoint(settings)[1] == {"api-key": "test-key"}


def test_private_guidance_does_not_enable_arbitrary_plain_http_or_change_chat():
    settings = get_settings().model_copy(
        update={
            "vimo_guidance_private_network": True,
            "vimo_ollama_base_url": "https://chat.example.org",
            "vimo_qdrant_url": qdrant.PRIVATE_QDRANT_URL,
        }
    )
    assert embeddings.embedding_url(settings) == embeddings.PRIVATE_OLLAMA_URL
    assert settings.vimo_ollama_base_url == "https://chat.example.org"
    with pytest.raises(qdrant.QdrantUnavailable):
        qdrant.endpoint(settings)
    settings.vimo_qdrant_api_key = SecretStr("private-key")
    assert qdrant.endpoint(settings) == (
        qdrant.PRIVATE_QDRANT_URL,
        {"api-key": "private-key"},
    )
    settings.vimo_qdrant_url = "http://example.org:6333"
    with pytest.raises(qdrant.QdrantUnavailable):
        qdrant.endpoint(settings)


@pytest.mark.asyncio
@pytest.mark.parametrize("present", [True, False])
async def test_the_model_is_only_downloaded_into_the_private_service(present):
    calls = []

    def handle(request):
        calls.append(str(request.url))
        if request.url.path == "/api/show":
            return httpx.Response(200 if present else 404, json={})
        return httpx.Response(200, json={"status": "success"})

    settings = get_settings()
    async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
        with pytest.raises(ValueError):
            await install_model.install(
                client,
                settings.model_copy(update={"vimo_guidance_private_network": False}),
            )
        assert calls == []
        installed = await install_model.install(
            client, settings.model_copy(update={"vimo_guidance_private_network": True})
        )
    assert installed is not present
    assert all(url.startswith(embeddings.PRIVATE_OLLAMA_URL) for url in calls)
    assert len(calls) == (1 if present else 2)
