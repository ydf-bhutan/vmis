import json
import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import SecretStr

from app.core.config import get_settings
from app.modules.assistant.agent import tools
from app.modules.assistant.guidance import embeddings, index, qdrant, search
from app.modules.assistant.guidance.catalog import GUIDES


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


@pytest.mark.asyncio
async def test_guide_tool_rechecks_auth_and_falls_back_to_keyword_search(monkeypatch):
    class Session:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_):
            pass

    actor = SimpleNamespace(id=uuid.uuid4())
    authenticate = AsyncMock(return_value=actor)
    retrieve = AsyncMock(
        return_value=[
            {"id": "account.change_password", "title": "Change your password"}
        ]
    )
    monkeypatch.setattr(tools, "get_session_factory", lambda: lambda: Session())
    monkeypatch.setattr(tools.user_tools, "actor_with_permissions", authenticate)
    monkeypatch.setattr(tools, "has_permission", AsyncMock(return_value=False))
    monkeypatch.setattr(
        tools.embeddings,
        "embed",
        AsyncMock(side_effect=embeddings.EmbeddingUnavailable()),
    )
    monkeypatch.setattr(tools.search, "search_guides", retrieve)
    credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials="synthetic")
    async with httpx.AsyncClient() as client:
        tool = next(
            t
            for t in tools.create_user_tools(credentials, get_settings(), client)
            if t.name == "search_platform_guides"
        )
        output = json.loads(await tool.ainvoke({"query": "change password"}))
    assert output["guides"][0]["title"] == "Change your password"
    assert authenticate.await_count == 2
    assert retrieve.await_args.args[3:] == (set(), None)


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
async def test_revoked_permissions_are_rechecked_after_search(monkeypatch):
    class Session:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_):
            pass

    actor = SimpleNamespace(id=uuid.uuid4())
    phase = 0

    async def authenticate(*_args):
        nonlocal phase
        phase += 1
        return actor

    async def permission(*_args):
        return phase == 1

    monkeypatch.setattr(tools, "get_session_factory", lambda: lambda: Session())
    monkeypatch.setattr(tools.user_tools, "actor_with_permissions", authenticate)
    monkeypatch.setattr(tools, "has_permission", permission)
    monkeypatch.setattr(
        tools.search,
        "search_guides",
        AsyncMock(return_value=[{"id": "profile.edit_photo"}]),
    )
    credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials="synthetic")
    tool = next(
        t
        for t in tools.create_user_tools(credentials, get_settings())
        if t.name == "search_platform_guides"
    )
    output = await tool.ainvoke({"query": "change photo"})
    assert "No reviewed guide" in output
    assert phase == 2
