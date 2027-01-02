"""Requests to Qdrant, with the server replaced."""

import json
import uuid

import httpx
import pytest

from app.core.config import get_settings
from app.modules.assistant.guidance.qdrant import QdrantUnavailable
from app.modules.knowledge.services import vector_index

pytestmark = pytest.mark.asyncio
DOCUMENT, VERSION, CHUNK = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()


def client(responses):
    calls = []

    def handle(request):
        body = json.loads(request.content) if request.content else None
        calls.append((request.method, request.url.path, body))
        status, result = responses.pop(0)
        return httpx.Response(status, json={"status": "ok", "result": result})

    return httpx.AsyncClient(transport=httpx.MockTransport(handle)), calls


@pytest.mark.parametrize(
    ("responses", "created"),
    [
        (
            [
                (404, None),
                (200, True),
                (200, {"payload_schema": {}}),
                (200, {}),
                (200, {}),
            ],
            {"document_id", "version_id"},
        ),
        # An earlier attempt stopped after the first field.
        (
            [(200, {"payload_schema": {"document_id": {}}}), (200, {})],
            {"version_id"},
        ),
        ([(200, {"payload_schema": {"document_id": {}, "version_id": {}}})], set()),
    ],
)
async def test_the_collection_gets_whatever_is_missing(responses, created):
    http, calls = client(responses)
    await vector_index.ensure_collection(http, get_settings())
    assert {
        body["field_name"] for _, path, body in calls if path.endswith("/index")
    } == created


async def test_only_other_points_of_the_same_document_are_removed():
    http, calls = client([(200, {}), (200, {})])
    await vector_index.remove_others(http, get_settings(), DOCUMENT, [CHUNK])
    await vector_index.remove_others(http, get_settings(), DOCUMENT, [])
    same = [{"key": "document_id", "match": {"value": str(DOCUMENT)}}]
    assert calls[0][2] == {
        "filter": {"must": same, "must_not": [{"has_id": [str(CHUNK)]}]}
    }
    assert calls[1][2] == {"filter": {"must": same}}


async def test_a_search_is_limited_to_the_given_versions():
    http, calls = client([(200, {"points": [{"id": str(CHUNK), "score": 0.9}]})])
    found = await vector_index.search(http, get_settings(), [0.1], [VERSION], limit=7)
    assert found == [CHUNK]
    assert calls[0][2]["filter"] == {
        "must": [{"key": "version_id", "match": {"any": [str(VERSION)]}}]
    }
    assert calls[0][2]["limit"] == 7


@pytest.mark.parametrize("response", [(500, None), (200, {"points": [{}]}), (200, {})])
async def test_an_unusable_answer_is_reported(response):
    http, _ = client([response])
    with pytest.raises(QdrantUnavailable):
        await vector_index.search(http, get_settings(), [0.1], [VERSION], limit=7)
