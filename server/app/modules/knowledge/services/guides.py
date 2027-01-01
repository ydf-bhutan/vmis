"""The platform guides Vimo may use: the text in the code, with changes from the page."""

import hashlib
from collections.abc import Collection, Iterable
from dataclasses import dataclass, field
from datetime import datetime
from operator import mul

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.assistant.guidance.catalog import GUIDES, ROUTES, Guide
from app.modules.assistant.guidance.embeddings import MODEL
from app.modules.knowledge.models import KnowledgeGuide, KnowledgeGuideVector
from app.modules.knowledge.repositories.search import texts_by_words
from app.modules.knowledge.services.search import fuse

MAX_GUIDES = 5
CANDIDATES = 12
# Kept apart from the versions in the code, which are small numbers.
FIRST_REVISION = 1_000_000
BY_ID = {guide.id: guide for guide in GUIDES}
# Unit vectors by text, so a question does not load all of them again.
_vectors: dict[str, list[float]] = {}


@dataclass(frozen=True)
class CurrentGuide:
    """A guide as Vimo uses it now."""

    original: Guide = field(repr=False)
    title: str
    content: str
    is_active: bool = True
    is_edited: bool = False
    # VMIS changed its own text after an administrator edited this guide.
    has_update: bool = False
    # Identifies the exact text, to recognise answers built on an older one.
    version: int = 1
    revision: int = 0
    updated_at: datetime | None = None

    @property
    def id(self) -> str:
        return self.original.id

    @property
    def url(self) -> str:
        return ROUTES[self.original.route_key]

    @property
    def text(self) -> str:
        return f"{self.title}\n{self.content}"

    @property
    def text_hash(self) -> str:
        return hashlib.sha256(f"{MODEL}\n{self.text}".encode()).hexdigest()


def allowed(guide: Guide, permissions: Collection[str]) -> bool:
    granted = set(permissions)
    return granted.issuperset(guide.permissions) and (
        not guide.any_permissions or not granted.isdisjoint(guide.any_permissions)
    )


def combine(guide: Guide, row: KnowledgeGuide | None) -> CurrentGuide:
    if row is None:
        return CurrentGuide(guide, guide.title, guide.content, version=guide.version)
    edited = row.is_edited
    return CurrentGuide(
        guide,
        row.title if edited else guide.title,
        row.content if edited else guide.content,
        is_active=row.is_active,
        is_edited=edited,
        has_update=edited and row.base_version != guide.version,
        version=FIRST_REVISION + row.revision if edited else guide.version,
        revision=row.revision,
        updated_at=row.updated_at,
    )


async def current_guides(db: AsyncSession) -> list[CurrentGuide]:
    rows = {row.guide_id: row for row in await db.scalars(select(KnowledgeGuide))}
    return [combine(guide, rows.get(guide.id)) for guide in GUIDES]


async def usable_guides(
    db: AsyncSession, permissions: Collection[str]
) -> dict[str, CurrentGuide]:
    """Guides that are switched on and describe pages this person may open."""
    return {
        guide.id: guide
        for guide in await current_guides(db)
        if guide.is_active and allowed(guide.original, permissions)
    }


async def search_guides(
    db: AsyncSession,
    guides: Iterable[CurrentGuide],
    question: str,
    vector: list[float] | None,
    *,
    limit: int = MAX_GUIDES,
) -> list[CurrentGuide]:
    """Best first. Without the question's vector, only words are compared."""
    by_id = {guide.id: guide for guide in guides}
    by_words = await texts_by_words(
        db,
        question,
        {key: guide.text for key, guide in by_id.items()},
        limit=CANDIDATES,
    )
    by_meaning = await _by_meaning(db, by_id, vector) if vector else []
    return [by_id[key] for key in fuse(by_words, by_meaning)[:limit]]


async def _by_meaning(
    db: AsyncSession, guides: dict[str, CurrentGuide], vector: list[float]
) -> list[str]:
    hashes = {key: guide.text_hash for key, guide in guides.items()}
    known = await _load_vectors(db, hashes.values())
    question = _unit(vector)
    scores = {
        key: sum(map(mul, question, known[text_hash]))
        for key, text_hash in hashes.items()
        if text_hash in known
    }
    return sorted(scores, key=lambda key: (-scores[key], key))[:CANDIDATES]


async def _load_vectors(
    db: AsyncSession, hashes: Collection[str]
) -> dict[str, list[float]]:
    if missing := set(hashes) - _vectors.keys():
        for row in await db.scalars(
            select(KnowledgeGuideVector).where(
                KnowledgeGuideVector.text_hash.in_(missing)
            )
        ):
            _vectors[row.text_hash] = _unit(row.embedding)
    if len(_vectors) > len(GUIDES) * 4:
        # Texts from earlier edits.
        for text_hash in _vectors.keys() - set(hashes):
            del _vectors[text_hash]
    return _vectors


def _unit(vector: list[float]) -> list[float]:
    length = sum(map(mul, vector, vector)) ** 0.5 or 1.0
    return [value / length for value in vector]
