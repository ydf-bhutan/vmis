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
# More than this from one document only when the others have nothing to add.
MAX_PER_DOCUMENT = 3
RANK_CONSTANT = 60

Sessions = Callable[[], AbstractAsyncContextManager[AsyncSession]]


@dataclass(frozen=True)
class SearchResult:
    sections: list[FoundSection] = field(default_factory=list)
    # False when only words were compared, because the meaning index did not answer.
    by_meaning: bool = True


def fuse[T](*rankings: Sequence[T]) -> list[T]:
    """Reciprocal rank fusion: agreement counts, incomparable scores do not."""
    scores: dict[T, float] = {}
    for ranking in rankings:
        for position, item in enumerate(ranking, start=1):
            scores[item] = scores.get(item, 0) + 1 / (RANK_CONSTANT + position)
    return sorted(scores, key=lambda item: (-scores[item], str(item)))


def spread(sections: Sequence[FoundSection], limit: int) -> list[FoundSection]:
    """The best sections, without one document crowding out another.

    Two documents that disagree should both be read.
    """
    first: list[FoundSection] = []
    rest: list[FoundSection] = []
    used: dict[uuid.UUID, int] = {}
    for section in sections:
        used[section.document_id] = used.get(section.document_id, 0) + 1
        crowded = used[section.document_id] > MAX_PER_DOCUMENT
        (rest if crowded else first).append(section)
    return (first + rest)[:limit]


async def search(
    sessions: Sessions,
    settings: Settings,
    client: httpx.AsyncClient,
    question: str,
    *,
    role_ids: Collection[uuid.UUID] | None,
    vector: list[float] | None = None,
    limit: int = MAX_SECTIONS,
) -> SearchResult:
    """Whole sections, best first, from documents a person with these roles may use.

    Without the question's vector, only words are compared.
    """
    async with sessions() as db:
        version_ids = await repo.published_versions(db, role_ids)
        by_words = await repo.chunks_by_words(
            db, question, version_ids, limit=CANDIDATES
        )
    if not version_ids:
        return SearchResult()
    by_meaning = (
        await _by_meaning(settings, client, vector, version_ids) if vector else None
    )
    ranked = fuse(by_words, by_meaning or [])
    async with sessions() as db:
        section_of = await repo.sections_of_chunks(db, ranked, version_ids)
        section_ids = list(
            dict.fromkeys(section_of[item] for item in ranked if item in section_of)
        )[: limit * 2]
        sections = await repo.load_sections(db, section_ids, role_ids)
    return SearchResult(spread(sections, limit), by_meaning is not None)


async def _by_meaning(
    settings: Settings,
    client: httpx.AsyncClient,
    vector: list[float],
    version_ids: list[uuid.UUID],
) -> list[uuid.UUID] | None:
    try:
        return await vector_index.search(
            client, settings, vector, version_ids, limit=CANDIDATES
        )
    except QdrantUnavailable:
        logger.warning("knowledge_search_words_only reason=index")
        return None


async def question_vector(
    settings: Settings, client: httpx.AsyncClient, question: str
) -> list[float] | None:
    try:
        return (await embed(client, settings, [question], query=True))[0]
    except EmbeddingUnavailable:
        logger.warning("knowledge_search_words_only reason=embedding")
        return None
