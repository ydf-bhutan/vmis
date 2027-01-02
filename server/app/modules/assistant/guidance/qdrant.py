"""Small Qdrant REST adapter with safe connection rules."""

from urllib.parse import urlsplit

import httpx

from app.core.config import Settings

PRIVATE_QDRANT_URL = "http://qdrant:6333"


class QdrantUnavailable(Exception):
    """Qdrant failed or is not configured safely."""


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
