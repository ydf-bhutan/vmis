"""Publish the reviewed catalog to a versioned Qdrant collection."""

import argparse
import asyncio

import httpx

from app.core.config import get_settings
from app.modules.assistant.guidance import qdrant
from app.modules.assistant.guidance.catalog import GUIDES, ROUTES
from app.modules.assistant.guidance.embeddings import MODEL, embed, embedding_url

EMBED_BATCH_SIZE = 16


async def publish(*, pull_private_model: bool = False) -> int:
    if len({guide.id for guide in GUIDES}) != len(GUIDES) or any(
        guide.route_key not in ROUTES for guide in GUIDES
    ):
        raise ValueError("Invalid guide catalog")
    settings = get_settings()
    texts = [f"{guide.title}\n{guide.content}" for guide in GUIDES]
    vectors: list[list[float]] = []
    async with httpx.AsyncClient(follow_redirects=False) as client:
        if pull_private_model:
            if not settings.vimo_guidance_private_network:
                raise ValueError(
                    "Model pull requires the private Compose Ollama service"
                )
            installed = await client.post(
                f"{embedding_url(settings)}/api/show", json={"model": MODEL}, timeout=10
            )
            if installed.status_code == 404:
                response = await client.post(
                    f"{embedding_url(settings)}/api/pull",
                    json={"model": MODEL, "stream": False},
                    timeout=httpx.Timeout(1_200, connect=10),
                )
                response.raise_for_status()
                if response.json().get("status") != "success":
                    raise RuntimeError(
                        "Ollama did not finish installing the embedding model"
                    )
            else:
                installed.raise_for_status()
        for start in range(0, len(texts), EMBED_BATCH_SIZE):
            vectors.extend(
                await embed(
                    client,
                    settings,
                    texts[start : start + EMBED_BATCH_SIZE],
                    query=False,
                )
            )
        await qdrant.upsert(client, settings, vectors)
    return len(GUIDES)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Publish reviewed Vimo guides to Qdrant"
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        required=True,
        help="Write the guide collection to VIMO_QDRANT_URL",
    )
    parser.add_argument("--pull-private-model", action="store_true")
    args = parser.parse_args()
    count = asyncio.run(publish(pull_private_model=args.pull_private_model))
    print(f"Published {count} reviewed guides.")


if __name__ == "__main__":
    main()
