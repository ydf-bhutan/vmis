"""Search by meaning: the Qdrant collection for document chunks.

PostgreSQL stays the source of truth. A point holds only identifiers, so an outdated
index can never show text or reveal a document.
"""

import hashlib
import uuid

import httpx

from app.core.config import Settings
from app.modules.assistant.guidance.embeddings import DIMENSIONS, MODEL
from app.modules.assistant.guidance.qdrant import QdrantUnavailable, request

# A different model gets its own collection, filled beside the old one.
COLLECTION = (
    "vmis_knowledge_"
    + hashlib.sha256(f"{MODEL}:{DIMENSIONS}".encode()).hexdigest()[:16]
)
PATH = f"/collections/{COLLECTION}"
KEYWORD_FIELDS = ("document_id", "version_id")


async def _call(
    client: httpx.AsyncClient, settings: Settings, method: str, path: str, body: dict
) -> dict:
    response = await request(client, settings, method, path, body=body)
    try:
        response.raise_for_status()
        result = response.json()["result"]
    except (httpx.HTTPError, KeyError, TypeError, ValueError):
        raise QdrantUnavailable("Qdrant refused the request.") from None
    return result if isinstance(result, dict) else {}


async def ensure_collection(client: httpx.AsyncClient, settings: Settings) -> None:
    """Create what is missing, also after an earlier attempt stopped halfway."""
    response = await request(client, settings, "GET", PATH)
    if response.status_code == 404:
        created = await request(
            client,
            settings,
            "PUT",
            PATH,
            body={"vectors": {"size": DIMENSIONS, "distance": "Cosine"}},
        )
        # Another worker may have created it first.
        if created.status_code not in {200, 201, 409}:
            raise QdrantUnavailable("Could not create the knowledge collection.")
        response = await request(client, settings, "GET", PATH)
    try:
        response.raise_for_status()
        fields = response.json()["result"]["payload_schema"]
        missing = [name for name in KEYWORD_FIELDS if name not in fields]
    except (httpx.HTTPError, KeyError, TypeError, ValueError):
        raise QdrantUnavailable("Could not open the knowledge collection.") from None
    for name in missing:
        await _call(
            client,
            settings,
            "PUT",
            f"{PATH}/index?wait=true",
            {"field_name": name, "field_schema": "uuid"},
        )


async def upsert(
    client: httpx.AsyncClient,
    settings: Settings,
    document_id: uuid.UUID,
    version_id: uuid.UUID,
    vectors: list[tuple[uuid.UUID, list[float]]],
) -> None:
    await _call(
        client,
        settings,
        "PUT",
        f"{PATH}/points?wait=true",
        {
            "points": [
                {
                    "id": str(chunk_id),
                    "vector": vector,
                    "payload": {
                        "document_id": str(document_id),
                        "version_id": str(version_id),
                    },
                }
                for chunk_id, vector in vectors
            ]
        },
    )


async def remove_others(
    client: httpx.AsyncClient,
    settings: Settings,
    document_id: uuid.UUID,
    keep: list[uuid.UUID],
) -> None:
    """Delete every point of the document except the ones just written."""
    condition: dict = {
        "must": [{"key": "document_id", "match": {"value": str(document_id)}}]
    }
    if keep:
        condition["must_not"] = [{"has_id": [str(item) for item in keep]}]
    await _call(
        client,
        settings,
        "POST",
        f"{PATH}/points/delete?wait=true",
        {"filter": condition},
    )


async def search(
    client: httpx.AsyncClient,
    settings: Settings,
    vector: list[float],
    version_ids: list[uuid.UUID],
    *,
    limit: int,
) -> list[uuid.UUID]:
    """Chunk IDs, best first, only from the versions this person may use."""
    result = await _call(
        client,
        settings,
        "POST",
        f"{PATH}/points/query",
        {
            "query": vector,
            "filter": {
                "must": [
                    {
                        "key": "version_id",
                        "match": {"any": [str(item) for item in version_ids]},
                    }
                ]
            },
            "limit": limit,
            "with_payload": False,
        },
    )
    try:
        return [uuid.UUID(str(point["id"])) for point in result["points"]]
    except (KeyError, TypeError, ValueError):
        raise QdrantUnavailable("Qdrant returned an invalid result.") from None
