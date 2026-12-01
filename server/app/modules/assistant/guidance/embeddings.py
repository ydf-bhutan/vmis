"""Ollama embedding adapter shared by indexing and retrieval."""

import math

import httpx
from fastapi import HTTPException

from app.core.config import Settings
from app.modules.assistant.providers import (
    ProviderConfig,
    ProviderError,
    resolve_provider,
)
from app.modules.assistant.services.spending import budgeted

MODEL = "nomic-embed-text:v1.5"
DIMENSIONS = 768
PRIVATE_OLLAMA_URL = "http://ollama:11434"


class EmbeddingUnavailable(Exception):
    """Embedding service failed or returned an invalid vector."""


def embedding_url(settings: Settings) -> str:
    if settings.vimo_guidance_private_network:
        return PRIVATE_OLLAMA_URL
    return resolve_provider(settings, "ollama", MODEL).url


async def embed(
    client: httpx.AsyncClient, settings: Settings, texts: list[str], *, query: bool
) -> list[list[float]]:
    if (
        not texts
        or len(texts) > 100
        or any(not text.strip() or len(text) > 6000 for text in texts)
    ):
        raise ValueError("Invalid embedding input")
    try:
        endpoint = embedding_url(settings)
        async with budgeted(ProviderConfig("ollama", MODEL, endpoint, None)):
            response = await client.post(
                f"{endpoint}/api/embed",
                json={
                    "model": MODEL,
                    "input": [
                        ("search_query: " if query else "search_document: ") + text
                        for text in texts
                    ],
                    "truncate": False,
                },
                timeout=10 if query else 120,
            )
        response.raise_for_status()
        vectors = response.json()["embeddings"]
        if not isinstance(vectors, list) or len(vectors) != len(texts):
            raise ValueError("Unexpected embedding count")
        for vector in vectors:
            if (
                not isinstance(vector, list)
                or len(vector) != DIMENSIONS
                or any(
                    isinstance(n, bool)
                    or not isinstance(n, (int, float))
                    or not math.isfinite(n)
                    for n in vector
                )
                or not any(vector)
            ):
                raise ValueError("Invalid embedding")
        return vectors
    except (
        HTTPException,
        httpx.HTTPError,
        ProviderError,
        ValueError,
        KeyError,
        TypeError,
    ) as exc:
        raise EmbeddingUnavailable(
            "Platform guidance embeddings are unavailable."
        ) from exc
