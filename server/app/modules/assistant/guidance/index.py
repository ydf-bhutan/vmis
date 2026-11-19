"""Publish the reviewed catalog to a versioned Qdrant collection."""

import argparse
import asyncio

import httpx

from app.core.config import get_settings
from app.modules.assistant.guidance import qdrant
from app.modules.assistant.guidance.catalog import GUIDES, ROUTES
from app.modules.assistant.guidance.embeddings import embed


async def publish() -> int:
    if len({guide.id for guide in GUIDES}) != len(GUIDES) or any(
        guide.route_key not in ROUTES for guide in GUIDES
    ):
        raise ValueError("Invalid guide catalog")
    settings = get_settings()
    async with httpx.AsyncClient(follow_redirects=False) as client:
        vectors = await embed(
            client,
            settings,
            [f"{guide.title}\n{guide.content}" for guide in GUIDES],
            query=False,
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
    parser.parse_args()
    print(f"Published {asyncio.run(publish())} reviewed guides.")


if __name__ == "__main__":
    main()
