"""Find sections by their words. PostgreSQL decides what a person may use."""

import uuid
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass

from sqlalchemy import Text, bindparam, func, or_, select, text
from sqlalchemy.dialects.postgresql import ARRAY, UUID
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.knowledge.constants import CONTENTS, DocumentStatus
from app.modules.knowledge.models import (
    KnowledgeChunk,
    KnowledgeDocument,
    KnowledgeDocumentRole,
    KnowledgeSection,
)

# BM25 with the usual constants (1.2 and 0.75), counted over the permitted text only.
# The built-in ranking ignores how rare a word is and found far fewer answers:
# see decisions/README.md.
BM25 = """
    WITH terms AS MATERIALIZED (
        SELECT lexeme FROM unnest(to_tsvector('english', :question))
    ), permitted AS MATERIALIZED (
        {permitted}
    ), size AS MATERIALIZED (
        SELECT count(*)::float8 AS chunks, avg(word_count)::float8 AS words
        FROM permitted
    ), found AS MATERIALIZED (
        SELECT chunk.id, chunk.word_count, word.lexeme,
               cardinality(word.positions)::float8 AS times
        FROM permitted AS chunk CROSS JOIN LATERAL unnest(chunk.search) AS word
        WHERE chunk.search @@ (
            SELECT to_tsquery('simple', string_agg(quote_literal(lexeme), ' | '))
            FROM terms
        ) AND word.lexeme IN (SELECT lexeme FROM terms)
    ), rarity AS (
        SELECT lexeme,
               ln(1 + (size.chunks - count(*) + 0.5) / (count(*) + 0.5)) AS weight
        FROM found, size GROUP BY lexeme, size.chunks
    )
    SELECT found.id
    FROM found JOIN rarity USING (lexeme) CROSS JOIN size
    GROUP BY found.id
    ORDER BY sum(
        rarity.weight * found.times * 2.2
        / (found.times + 1.2 * (0.25 + 0.75 * found.word_count / size.words))
    ) DESC, found.id
    LIMIT :limit
"""
CHUNKS_BY_WORDS = text(
    BM25.format(
        permitted="""
        SELECT id, search, word_count FROM knowledge_chunks
        WHERE version_id = ANY(:version_ids)
        """
    )
).bindparams(bindparam("version_ids", type_=ARRAY(UUID(as_uuid=True))))
TEXTS_BY_WORDS = text(
    BM25.format(
        permitted="""
        SELECT id, search, length(search) AS word_count
        FROM unnest(:ids, :texts) AS item(id, content)
        CROSS JOIN LATERAL to_tsvector('english', content) AS search
        """
    )
).bindparams(bindparam("ids", type_=ARRAY(Text)), bindparam("texts", type_=ARRAY(Text)))


@dataclass(frozen=True)
class FoundSection:
    """A whole section with its source, as it is shown and given to Vimo."""

    id: uuid.UUID
    document_id: uuid.UUID
    version_id: uuid.UUID
    title: str
    headings: list[str]
    content: str
    page_start: int | None
    page_end: int | None


@dataclass(frozen=True)
class OutlineEntry:
    """Where a section stands in its document, and how long it is."""

    id: uuid.UUID
    position: int
    headings: list[str]
    characters: int


async def published_versions(
    db: AsyncSession, role_ids: Collection[uuid.UUID] | None
) -> list[uuid.UUID]:
    """Versions Vimo may use for someone with these roles. None means every role."""
    statement = select(KnowledgeDocument.published_version_id).where(
        KnowledgeDocument.status == DocumentStatus.PUBLISHED,
        KnowledgeDocument.published_version_id.is_not(None),
        KnowledgeDocument.deleted_at.is_(None),
    )
    if role_ids is not None:
        statement = statement.where(
            or_(
                KnowledgeDocument.access_all.is_(True),
                KnowledgeDocument.id.in_(
                    select(KnowledgeDocumentRole.document_id).where(
                        KnowledgeDocumentRole.role_id.in_(list(role_ids))
                    )
                ),
            )
        )
    return [item for item in await db.scalars(statement) if item is not None]


async def usable_documents(
    db: AsyncSession,
    document_ids: Collection[uuid.UUID],
    role_ids: Collection[uuid.UUID],
) -> dict[uuid.UUID, uuid.UUID]:
    """Which of these documents the person may use now, with the published version."""
    rows = await db.execute(
        select(KnowledgeDocument.id, KnowledgeDocument.published_version_id).where(
            KnowledgeDocument.id.in_(list(document_ids)),
            KnowledgeDocument.published_version_id.in_(
                await published_versions(db, role_ids)
            ),
        )
    )
    return {document_id: version_id for document_id, version_id in rows}


async def chunks_by_words(
    db: AsyncSession, question: str, version_ids: Sequence[uuid.UUID], *, limit: int
) -> list[uuid.UUID]:
    """Chunk IDs, best first."""
    if not version_ids:
        return []
    return list(
        await db.scalars(
            CHUNKS_BY_WORDS,
            {"question": question, "version_ids": list(version_ids), "limit": limit},
        )
    )


async def texts_by_words(
    db: AsyncSession, question: str, texts: Mapping[str, str], *, limit: int
) -> list[str]:
    """Keys of a few short texts that are not stored as chunks, best first."""
    if not texts:
        return []
    return list(
        await db.scalars(
            TEXTS_BY_WORDS,
            {
                "question": question,
                "ids": list(texts),
                "texts": list(texts.values()),
                "limit": limit,
            },
        )
    )


async def sections_of_chunks(
    db: AsyncSession, chunk_ids: Sequence[uuid.UUID], version_ids: Sequence[uuid.UUID]
) -> dict[uuid.UUID, uuid.UUID]:
    """Section of each chunk, dropping chunks this person may not use."""
    rows = await db.execute(
        select(KnowledgeChunk.id, KnowledgeChunk.section_id).where(
            KnowledgeChunk.id.in_(list(chunk_ids)),
            KnowledgeChunk.version_id.in_(list(version_ids)),
        )
    )
    return {chunk_id: section_id for chunk_id, section_id in rows}


async def outlines(
    db: AsyncSession, version_ids: Collection[uuid.UUID]
) -> dict[uuid.UUID, list[OutlineEntry]]:
    """The sections of these versions in the order of the text, without their content."""
    rows = await db.execute(
        select(
            KnowledgeSection.version_id,
            KnowledgeSection.id,
            KnowledgeSection.position,
            KnowledgeSection.headings,
            func.length(KnowledgeSection.content),
        )
        .where(
            KnowledgeSection.version_id.in_(list(version_ids)),
            # The list of headings repeats what the sections say.
            KnowledgeSection.headings != [CONTENTS],
        )
        .order_by(KnowledgeSection.version_id, KnowledgeSection.position)
    )
    result: dict[uuid.UUID, list[OutlineEntry]] = {}
    for version_id, *values in rows:
        result.setdefault(version_id, []).append(OutlineEntry(*values))
    return result


async def load_sections(
    db: AsyncSession,
    section_ids: Sequence[uuid.UUID],
    role_ids: Collection[uuid.UUID] | None,
) -> list[FoundSection]:
    """In the given order, checking again what is published and permitted."""
    permitted = await published_versions(db, role_ids)
    rows = (
        await db.execute(
            select(
                KnowledgeSection.id,
                KnowledgeDocument.id.label("document_id"),
                KnowledgeSection.version_id,
                KnowledgeDocument.title,
                KnowledgeSection.headings,
                KnowledgeSection.content,
                KnowledgeSection.page_start,
                KnowledgeSection.page_end,
            )
            .join(
                KnowledgeDocument,
                KnowledgeDocument.published_version_id == KnowledgeSection.version_id,
            )
            .where(
                KnowledgeSection.id.in_(list(section_ids)),
                KnowledgeSection.version_id.in_(permitted),
            )
        )
    ).all()
    found = {row.id: FoundSection(**row._mapping) for row in rows}
    return [found[item] for item in section_ids if item in found]
