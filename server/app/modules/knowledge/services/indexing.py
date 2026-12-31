"""Make the meaning index match what is published for one document."""

import logging

import httpx
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.modules.assistant.guidance.embeddings import MODEL, EmbeddingUnavailable, embed
from app.modules.assistant.guidance.qdrant import QdrantUnavailable
from app.modules.knowledge.constants import DocumentStatus
from app.modules.knowledge.models import KnowledgeChunk, KnowledgeDocument
from app.modules.knowledge.services import jobs, vector_index
from app.modules.knowledge.services.jobs import Claim

logger = logging.getLogger("vmis.knowledge")
EMBED_BATCH = 16
UPSERT_BATCH = 64


async def index_document(
    sessions: async_sessionmaker[AsyncSession], settings: Settings, job: Claim
) -> None:
    """Safe to repeat. Until it succeeds, keyword search still finds the document."""
    try:
        async with httpx.AsyncClient(follow_redirects=False) as client:
            await _index(sessions, settings, client, job)
    except EmbeddingUnavailable:
        await _finish(sessions, job, "EMBEDDING_UNAVAILABLE")
    except QdrantUnavailable:
        await _finish(sessions, job, "INDEX_UNAVAILABLE")
    else:
        await _finish(sessions, job, None)


async def _index(sessions, settings: Settings, client: httpx.AsyncClient, job: Claim):
    async with sessions() as db:
        document = await db.get(KnowledgeDocument, job.document_id)
        version_id = (
            document.published_version_id
            if document
            and not document.deleted_at
            and document.status == DocumentStatus.PUBLISHED
            else None
        )
        await db.rollback()
    if version_id is None:
        await vector_index.ensure_collection(client, settings)
        await vector_index.remove_others(client, settings, job.document_id, [])
        return
    await _embed_missing(sessions, settings, client, version_id)
    await vector_index.ensure_collection(client, settings)
    async with sessions() as db:
        rows = (
            await db.execute(
                select(KnowledgeChunk.id, KnowledgeChunk.embedding)
                .where(
                    KnowledgeChunk.version_id == version_id,
                    KnowledgeChunk.embedding_model == MODEL,
                )
                .order_by(KnowledgeChunk.position)
            )
        ).all()
        await db.rollback()
    for start in range(0, len(rows), UPSERT_BATCH):
        await vector_index.upsert(
            client,
            settings,
            job.document_id,
            version_id,
            [(row.id, row.embedding) for row in rows[start : start + UPSERT_BATCH]],
        )
    # Last, so the document never disappears from the index in between.
    await vector_index.remove_others(
        client, settings, job.document_id, [row.id for row in rows]
    )


async def _embed_missing(
    sessions, settings: Settings, client: httpx.AsyncClient, version_id
) -> None:
    """Every batch is saved, so an interrupted run continues where it stopped."""
    while True:
        async with sessions() as db:
            rows = (
                await db.execute(
                    select(KnowledgeChunk.id, KnowledgeChunk.content)
                    .where(
                        KnowledgeChunk.version_id == version_id,
                        KnowledgeChunk.embedding_model.is_distinct_from(MODEL),
                    )
                    .order_by(KnowledgeChunk.position)
                    .limit(EMBED_BATCH)
                )
            ).all()
            await db.rollback()
        if not rows:
            return
        vectors = await embed(
            client, settings, [row.content for row in rows], query=False
        )
        async with sessions() as db:
            for row, vector in zip(rows, vectors, strict=True):
                await db.execute(
                    update(KnowledgeChunk)
                    .where(KnowledgeChunk.id == row.id)
                    .values(embedding=vector, embedding_model=MODEL)
                )
            await db.commit()


async def _finish(sessions, job: Claim, error: str | None) -> None:
    async with sessions() as db:
        await jobs.finish(db, job, error=error, retry=error is not None)
        await db.commit()
    if error:
        logger.warning(
            "knowledge_index_waiting document_id=%s code=%s attempts=%s",
            job.document_id,
            error,
            job.attempts,
        )
