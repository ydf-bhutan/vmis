"""Find the sections that may answer a question, by words and by meaning.

Words find names, codes and numbers. Meaning finds questions asked in other words.
When the meaning index is down, words alone still give useful results.
"""

import logging
import uuid
from collections.abc import Callable, Collection, Sequence
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass, field

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.modules.assistant.guidance.embeddings import EmbeddingUnavailable, embed
from app.modules.assistant.guidance.qdrant import QdrantUnavailable
from app.modules.knowledge.repositories import search as repo
from app.modules.knowledge.repositories.search import FoundSection
from app.modules.knowledge.services import vector_index

logger = logging.getLogger("vmis.knowledge")
CANDIDATES = 30
MAX_SECTIONS = 5
RANK_CONSTANT = 60

Sessions = Callable[[], AbstractAsyncContextManager[AsyncSession]]


@dataclass(frozen=True)
class SearchResult:
    sections: list[FoundSection] = field(default_factory=list)
    # False when only words were compared, because the meaning index did not answer.
    by_meaning: bool = True


def fuse(*rankings: Sequence[uuid.UUID]) -> list[uuid.UUID]:
    """Reciprocal rank fusion: agreement counts, incomparable scores do not."""
    scores: dict[uuid.UUID, float] = {}
    for ranking in rankings:
        for position, item in enumerate(ranking, start=1):
            scores[item] = scores.get(item, 0) + 1 / (RANK_CONSTANT + position)
    return sorted(scores, key=lambda item: (-scores[item], str(item)))


async def search(
    sessions: Sessions,
    settings: Settings,
    client: httpx.AsyncClient,
    question: str,
    *,
    role_ids: Collection[uuid.UUID] | None,
    limit: int = MAX_SECTIONS,
) -> SearchResult:
    """Whole sections, best first, from documents a person with these roles may use."""
    async with sessions() as db:
        version_ids = await repo.published_versions(db, role_ids)
        by_words = await repo.chunks_by_words(
            db, question, version_ids, limit=CANDIDATES
        )
    if not version_ids:
        return SearchResult()
    by_meaning = await _by_meaning(settings, client, question, version_ids)
    ranked = fuse(by_words, by_meaning or [])
    async with sessions() as db:
        section_of = await repo.sections_of_chunks(db, ranked, version_ids)
        section_ids = list(
            dict.fromkeys(section_of[item] for item in ranked if item in section_of)
        )[:limit]
        sections = await repo.load_sections(db, section_ids, role_ids)
    return SearchResult(sections, by_meaning is not None)


async def _by_meaning(
    settings: Settings,
    client: httpx.AsyncClient,
    question: str,
    version_ids: list[uuid.UUID],
) -> list[uuid.UUID] | None:
    try:
        vector = (await embed(client, settings, [question], query=True))[0]
        return await vector_index.search(
            client, settings, vector, version_ids, limit=CANDIDATES
        )
    except (EmbeddingUnavailable, QdrantUnavailable) as exc:
        logger.warning("knowledge_search_words_only reason=%s", type(exc).__name__)
        return None
