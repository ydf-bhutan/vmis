"""Opt-in real Qdrant test using a dedicated disposable loopback instance."""

import os
import uuid

import httpx
import pytest

from app.core.config import get_settings
from app.modules.assistant.guidance import qdrant, search
from app.modules.assistant.guidance.catalog import GUIDES


@pytest.mark.asyncio
async def test_publish_and_permission_filtered_search_against_qdrant(monkeypatch):
    url = os.environ.get("VMIS_TEST_QDRANT_URL")
    if not url:
        pytest.skip(
            "Set VMIS_TEST_QDRANT_URL to the dedicated disposable test instance"
        )
    if url != "http://127.0.0.1:16335":
        pytest.fail(
            "Qdrant integration tests require the dedicated loopback test target"
        )
    settings = get_settings().model_copy(
        update={"vimo_qdrant_url": url, "vimo_qdrant_api_key": None}
    )
    monkeypatch.setattr(qdrant, "COLLECTION", f"vmis_test_guides_{uuid.uuid4().hex}")
    vectors = []
    for i, _ in enumerate(GUIDES):
        vector = [0.0] * 768
        vector[i] = 1.0
        vectors.append(vector)
    photo_index = next(
        i for i, guide in enumerate(GUIDES) if guide.id == "profile.edit_photo"
    )
    photo = GUIDES[photo_index]
    async with httpx.AsyncClient() as client:
        await qdrant.upsert(client, settings, vectors)
        await qdrant.upsert(client, settings, vectors)  # Safe repeat publication.
        denied = await search.search_guides(
            client, settings, "unrelatedword", set(), vectors[photo_index]
        )
        assert photo.id not in {guide["id"] for guide in denied}
        found = await search.search_guides(
            client,
            settings,
            "unrelatedword",
            set(photo.permissions),
            vectors[photo_index],
        )
        assert found[0]["id"] == photo.id
