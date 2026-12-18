import json
from pathlib import Path
from unittest.mock import AsyncMock
from urllib.parse import urlsplit

import httpx
import pytest
from pydantic import SecretStr

from app.core.config import get_settings
from app.modules.assistant.guidance import embeddings, index, qdrant, search
from app.modules.assistant.guidance.catalog import GUIDES, ROUTES
from app.modules.assistant.tools import guidance as guidance_tool
from tests.support.vimo import fake_live_actor, make_context


def test_guide_links_point_to_existing_pages():
    app_dir = Path(__file__).resolve().parents[4] / "client" / "app"
    assert len({guide.id for guide in GUIDES}) == len(GUIDES)
    for guide in GUIDES:
        route = urlsplit(ROUTES[guide.route_key])
        assert not route.scheme and not route.netloc and route.path.startswith("/")
        assert (app_dir / route.path.lstrip("/") / "page.tsx").is_file(), guide.id


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("query", "permissions", "expected"),
    [
        (
            "submit feedback for an event I attended",
            {"activities.read", "registrations.create"},
            "participation.feedback",
        ),
        (
            "mark or correct volunteer attendance",
            {"events.read", "registrations.read", "checkins.record"},
            "events.attendance",
        ),
        (
            "verify volunteer consent documents",
            {"volunteers.consents.read_scoped"},
            "onboarding.consent_review",
        ),
        (
            "prepare consolidated Dzongkhag report",
            {"reports.read"},
            "reports.consolidated",
        ),
    ],
)
async def test_keyword_search_finds_platform_workflows(query, permissions, expected):
    found = await search.search_guides(None, get_settings(), query, permissions, None)
    assert found[0]["id"] == expected


@pytest.mark.asyncio
async def test_keyword_search_omits_workflows_without_required_permissions():
    found = await search.search_guides(
        None,
        get_settings(),
        "mark or correct volunteer attendance",
        {"events.read"},
        None,
    )
    assert "events.attendance" not in {guide["id"] for guide in found}


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "query",
    [
        "webhook subscription configuration",
        "webhook notification integration",
        "webhook external integration API",
    ],
)
async def test_keyword_search_ignores_single_overlaps_on_uncatalogued_topics(query):
    permissions = {
        permission
        for guide in GUIDES
        for permission in (*guide.permissions, *guide.any_permissions)
    }
    assert (
        await search.search_guides(None, get_settings(), query, permissions, None) == []
    )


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


@pytest.mark.asyncio
async def test_search_filters_unauthorized_and_stale_qdrant_points():
    photo = next(g for g in GUIDES if g.id == "profile.edit_photo")
    password = next(g for g in GUIDES if g.id == "account.change_password")
    requests = []

    def handle(request):
        requests.append(json.loads(request.content))
        return httpx.Response(
            200,
            json={
                "result": {
                    "points": [
                        {
                            "id": qdrant.point_id(photo.id),
                            "payload": {
                                "guide_id": photo.id,
                                "version": photo.version,
                                "catalog_hash": qdrant.CATALOG_HASH,
                            },
                        },
                        {
                            "id": qdrant.point_id(password.id),
                            "payload": {
                                "guide_id": password.id,
                                "version": password.version,
                                "catalog_hash": "stale",
                            },
                        },
                    ]
                }
            },
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
        found = await search.search_guides(
            client, get_settings(), "unrelatedterm", set(), [1.0] * 768
        )
    assert found == []
    requested_ids = requests[0]["filter"]["must"][0]["has_id"]
    assert qdrant.point_id(photo.id) not in requested_ids
    assert qdrant.point_id(password.id) in requested_ids


@pytest.mark.asyncio
async def test_keyword_fallback_works_when_qdrant_is_down():
    def handle(_):
        raise httpx.ConnectError("offline")

    async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
        found = await search.search_guides(
            client, get_settings(), "change my password", set(), [1.0] * 768
        )
    assert found[0]["id"] == "account.change_password"
    assert found[0]["url"] == "/dashboard/settings/security"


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
async def test_guide_tool_rechecks_auth_and_falls_back_to_keyword_search(monkeypatch):
    retrieve = AsyncMock(
        return_value=[
            {"id": "account.change_password", "title": "Change your password"}
        ]
    )
    monkeypatch.setattr(
        guidance_tool.embeddings,
        "embed",
        AsyncMock(side_effect=embeddings.EmbeddingUnavailable()),
    )
    monkeypatch.setattr(guidance_tool.search, "search_guides", retrieve)
    async with httpx.AsyncClient() as client:
        context = make_context(http=client)
        authenticate = fake_live_actor(monkeypatch, context)
        tool = guidance_tool.build(context)
        output = json.loads(await tool.ainvoke({"query": "change password"}))
    assert output["guides"][0]["title"] == "Change your password"
    assert authenticate.await_count == 2
    assert retrieve.await_args.args[3:] == (frozenset(), None)
    assert context.evidence.guides


@pytest.mark.asyncio
async def test_failed_embedding_does_not_write_qdrant(monkeypatch):
    monkeypatch.setattr(
        index, "embed", AsyncMock(side_effect=embeddings.EmbeddingUnavailable())
    )
    upsert = AsyncMock()
    monkeypatch.setattr(index.qdrant, "upsert", upsert)
    with pytest.raises(embeddings.EmbeddingUnavailable):
        await index.publish()
    upsert.assert_not_awaited()


@pytest.mark.asyncio
async def test_index_publishes_all_guides_in_catalog_order(monkeypatch):
    documents = [f"{guide.title}\n{guide.content}" for guide in GUIDES]
    vectors = [[float(position + 1)] for position in range(len(documents))]
    seen = []

    async def embed_batch(_client, _settings, texts, *, query):
        assert not query
        assert len(texts) <= index.EMBED_BATCH_SIZE
        start = len(seen)
        seen.extend(texts)
        return vectors[start : len(seen)]

    monkeypatch.setattr(index, "embed", embed_batch)
    upsert = AsyncMock()
    monkeypatch.setattr(index.qdrant, "upsert", upsert)
    assert await index.publish() == len(GUIDES)
    assert seen == documents
    assert upsert.await_args.args[2] == vectors


@pytest.mark.asyncio
async def test_revoked_permissions_are_rechecked_after_search(monkeypatch):
    context = make_context()
    authenticate = fake_live_actor(
        monkeypatch,
        context,
        lambda count: (
            {"profile.read", "profile.update", "files.upload"} if count == 1 else set()
        ),
    )
    monkeypatch.setattr(
        guidance_tool.embeddings,
        "embed",
        AsyncMock(side_effect=embeddings.EmbeddingUnavailable()),
    )
    monkeypatch.setattr(
        guidance_tool.search,
        "search_guides",
        AsyncMock(return_value=[{"id": "profile.edit_photo"}]),
    )
    output = await guidance_tool.build(context).ainvoke({"query": "change photo"})
    assert "No reviewed guide" in output
    assert authenticate.await_count == 2
