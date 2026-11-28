"""Small Qdrant REST adapter for Vimo's versioned, isolated guide index."""

import hashlib
import json
import uuid
from dataclasses import asdict
from urllib.parse import urlsplit

import httpx

from app.core.config import Settings
from app.modules.assistant.guidance.catalog import GUIDES
from app.modules.assistant.guidance.embeddings import DIMENSIONS, MODEL

CATALOG_HASH = hashlib.sha256(
    json.dumps(
        {"model": MODEL, "guides": [asdict(guide) for guide in GUIDES]},
        sort_keys=True,
        ensure_ascii=True,
        separators=(",", ":"),
    ).encode()
).hexdigest()
COLLECTION = f"vmis_guides_{CATALOG_HASH[:24]}"
PRIVATE_QDRANT_URL = "http://qdrant:6333"


class QdrantUnavailable(Exception):
    """Qdrant failed or is not configured safely."""


def point_id(guide_id: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"vmis:guidance:{guide_id}"))


def endpoint(settings: Settings) -> tuple[str, dict[str, str]]:
    try:
        parts = urlsplit(settings.vimo_qdrant_url)
        if (
            not parts.hostname
            or parts.username
            or parts.password
            or parts.query
            or parts.fragment
            or parts.scheme not in {"http", "https"}
        ):
            raise ValueError
        is_local = parts.hostname in {"localhost", "127.0.0.1", "::1"}
        key = settings.vimo_qdrant_api_key
        private_service = (
            settings.vimo_guidance_private_network
            and settings.vimo_qdrant_url.rstrip("/") == PRIVATE_QDRANT_URL
        )
        if not is_local and (
            (parts.scheme != "https" and not private_service)
            or not key
            or not key.get_secret_value().strip()
        ):
            raise ValueError
        headers = {"api-key": key.get_secret_value().strip()} if key else {}
        return settings.vimo_qdrant_url.rstrip("/"), headers
    except ValueError:
        raise QdrantUnavailable("Qdrant configuration is invalid.") from None


async def request(
    client: httpx.AsyncClient,
    settings: Settings,
    method: str,
    path: str,
    *,
    body: dict | None = None,
) -> httpx.Response:
    base, headers = endpoint(settings)
    try:
        response = await client.request(
            method,
            base + path,
            headers=headers,
            json=body,
            timeout=10,
            follow_redirects=False,
        )
        return response
    except httpx.HTTPError as exc:
        raise QdrantUnavailable("Qdrant is unavailable.") from exc


async def ensure_collection(client: httpx.AsyncClient, settings: Settings) -> None:
    path = f"/collections/{COLLECTION}"
    response = await request(client, settings, "GET", path)
    if response.status_code == 404:
        created = await request(
            client,
            settings,
            "PUT",
            path,
            body={"vectors": {"size": DIMENSIONS, "distance": "Cosine"}},
        )
        # A concurrent publisher may have created it since our initial GET.
        if created.status_code not in (200, 201, 409):
            existing = await request(client, settings, "GET", path)
            if existing.status_code != 200:
                raise QdrantUnavailable("Could not create the guide collection.")
        response = await request(client, settings, "GET", path)
    try:
        response.raise_for_status()
        vectors = response.json()["result"]["config"]["params"]["vectors"]
        if vectors["size"] != DIMENSIONS or vectors["distance"].lower() != "cosine":
            raise ValueError
    except (httpx.HTTPError, KeyError, TypeError, ValueError, AttributeError):
        raise QdrantUnavailable(
            "Guide collection has an incompatible configuration."
        ) from None


async def upsert(
    client: httpx.AsyncClient, settings: Settings, vectors: list[list[float]]
) -> None:
    await ensure_collection(client, settings)
    points = [
        {
            "id": point_id(guide.id),
            "vector": vector,
            "payload": {
                "guide_id": guide.id,
                "version": guide.version,
                "catalog_hash": CATALOG_HASH,
            },
        }
        for guide, vector in zip(GUIDES, vectors, strict=True)
    ]
    response = await request(
        client,
        settings,
        "PUT",
        f"/collections/{COLLECTION}/points?wait=true",
        body={"points": points},
    )
    try:
        response.raise_for_status()
        if response.json().get("status") != "ok":
            raise ValueError
    except (httpx.HTTPError, ValueError, TypeError):
        raise QdrantUnavailable("Could not publish the guide index.") from None
