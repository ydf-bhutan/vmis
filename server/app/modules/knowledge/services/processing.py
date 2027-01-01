"""Read a version, split it and save the result in one step."""

import hashlib
import logging
import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import delete, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.integrations.object_storage.base import ObjectStorageBackend
from app.integrations.object_storage.exceptions import (
    ObjectNotFound,
    ObjectStorageError,
)
from app.modules.files.constants import FileStatus
from app.modules.files.models import File
from app.modules.knowledge.constants import (
    CORRECTION,
    MARKDOWN,
    DocumentStatus,
    VersionStatus,
)
from app.modules.knowledge.models import (
    KnowledgeChunk,
    KnowledgeDocument,
    KnowledgeSection,
    KnowledgeVersion,
)
from app.modules.knowledge.readers.blocks import READER_VERSION
from app.modules.knowledge.repositories import jobs as job_requests
from app.modules.knowledge.services import jobs
from app.modules.knowledge.services.jobs import Claim
from app.modules.knowledge.services.reader import ReaderFailed, read_document

logger = logging.getLogger("vmis.knowledge")
Sessions = async_sessionmaker[AsyncSession]


async def process_version(
    sessions: Sessions, storage: ObjectStorageBackend, job: Claim
) -> None:
    assert job.version_id is not None
    if job.attempts > jobs.MAX_PROCESS_ATTEMPTS:
        # The worker died on every attempt, so this file is the likely cause.
        await _save_failure(sessions, job, "REPEATED_FAILURE")
        return
    async with sessions() as db:
        version = await db.get(KnowledgeVersion, job.version_id)
        document = await db.get(KnowledgeDocument, job.document_id)
        file = (
            await db.get(File, version.file_id) if version and version.file_id else None
        )
        # No transaction stays open while the file is read; the values are kept.
        db.expunge_all()
        await db.rollback()
    if version is None or document is None or document.deleted_at:
        async with sessions() as db:
            await jobs.finish(db, job)
            await db.commit()
        return
    try:
        mime_type, content = await _source(storage, version, file)
        result = await read_document(mime_type, document.title, content)
    except ReaderFailed as error:
        await _save_failure(sessions, job, error.code)
        return
    except (ObjectNotFound, ObjectStorageError) as error:
        missing = isinstance(error, ObjectNotFound)
        if missing or job.attempts >= jobs.MAX_PROCESS_ATTEMPTS:
            await _save_failure(
                sessions, job, "FILE_MISSING" if missing else "STORAGE_UNAVAILABLE"
            )
        else:
            async with sessions() as db:
                await jobs.finish(db, job, error="STORAGE_UNAVAILABLE", retry=True)
                await db.commit()
        return
    await _save_result(sessions, job, result, document.title)


async def _source(
    storage: ObjectStorageBackend, version: KnowledgeVersion, file: File | None
) -> tuple[str, bytes]:
    if version.source_text is not None:
        kind = CORRECTION if version.original_version_id else MARKDOWN
        return kind, version.source_text.encode()
    if (
        file is None
        or file.status != FileStatus.READY
        or not file.size_bytes
        or not file.etag
        or not file.detected_mime_type
    ):
        raise ReaderFailed("FILE_MISSING")
    content = await storage.get_object_range(
        file.bucket, file.object_key, file.size_bytes, etag=file.etag
    )
    if hashlib.sha256(content).hexdigest() != version.checksum_sha256:
        raise ReaderFailed("FILE_CHANGED")
    return file.detected_mime_type, content


async def _lock_document(
    db: AsyncSession, document_id: uuid.UUID
) -> KnowledgeDocument | None:
    """Always the first lock, as on the page, so the two never wait for each other."""
    return await db.scalar(
        select(KnowledgeDocument)
        .where(KnowledgeDocument.id == document_id)
        .with_for_update()
    )


async def _save_failure(sessions: Sessions, job: Claim, code: str) -> None:
    """A version that was readable before keeps its text; only a new one fails."""
    async with sessions() as db:
        await _lock_document(db, job.document_id)
        await jobs.finish(db, job, error=code)
        version = await db.get(KnowledgeVersion, job.version_id, with_for_update=True)
        if version and version.status == VersionStatus.PROCESSING:
            version.status = VersionStatus.FAILED
            version.error_code = code
            version.processed_at = datetime.now(UTC)
        await db.commit()
    logger.warning(
        "knowledge_version_failed version_id=%s code=%s", job.version_id, code
    )


async def _save_result(
    sessions: Sessions, job: Claim, result: dict[str, Any], title: str
) -> None:
    async with sessions() as db:
        document = await _lock_document(db, job.document_id)
        await jobs.confirm(db, job)
        version = await db.get(KnowledgeVersion, job.version_id)
        if document is None or version is None or document.title != title:
            # Deleted or renamed meanwhile; a rename has asked for a new run.
            raise jobs.LeaseLost
        chunk_count = await _replace_text(db, version.id, result["sections"])
        version.status = VersionStatus.READY
        version.error_code = None
        version.warnings = [
            {"code": code, "pages": pages} for code, pages in result["warnings"].items()
        ]
        version.page_count = result["page_count"]
        version.reader_version = READER_VERSION
        version.processed_at = datetime.now(UTC)
        await jobs.finish(db, job)
        if (
            document.status == DocumentStatus.PUBLISHED
            and document.published_version_id == version.id
        ):
            await job_requests.request_indexing(db, document.id)
        await db.commit()
    logger.info(
        "knowledge_version_ready version_id=%s sections=%s chunks=%s",
        job.version_id,
        len(result["sections"]),
        chunk_count,
    )


async def _replace_text(
    db: AsyncSession, version_id: uuid.UUID, items: list[dict[str, Any]]
) -> int:
    known = await _known_embeddings(db, version_id, items)
    await db.execute(
        delete(KnowledgeSection).where(KnowledgeSection.version_id == version_id)
    )
    sections: list[KnowledgeSection] = []
    chunks: list[KnowledgeChunk] = []
    for item in items:
        section = KnowledgeSection(
            id=uuid.uuid4(),
            version_id=version_id,
            position=len(sections),
            headings=item["headings"],
            content=item["content"],
            page_start=item["page_start"],
            page_end=item["page_end"],
        )
        sections.append(section)
        for content in item["chunks"]:
            digest = _digest(content)
            embedding, model = known.get(digest, (None, None))
            chunks.append(
                KnowledgeChunk(
                    section_id=section.id,
                    version_id=version_id,
                    position=len(chunks),
                    content=content,
                    content_hash=digest,
                    word_count=0,
                    embedding=embedding,
                    embedding_model=model,
                )
            )
    db.add_all(sections)
    await db.flush()
    db.add_all(chunks)
    await db.flush()
    await db.execute(COUNT_WORDS, {"version_id": version_id})
    return len(chunks)


COUNT_WORDS = text("""
    UPDATE knowledge_chunks SET word_count = (
        SELECT COALESCE(SUM(CARDINALITY(positions)), 0) FROM UNNEST(search)
    ) WHERE version_id = :version_id
""")


def _digest(content: str) -> str:
    return hashlib.sha256(content.encode()).hexdigest()


async def _known_embeddings(
    db: AsyncSession, version_id: uuid.UUID, sections: list[dict[str, Any]]
) -> dict[str, tuple[list[float] | None, str | None]]:
    """Embeddings of identical chunks, so an unchanged page costs nothing."""
    digests = {_digest(content) for item in sections for content in item["chunks"]}
    document_id = (
        select(KnowledgeVersion.document_id)
        .where(KnowledgeVersion.id == version_id)
        .scalar_subquery()
    )
    rows = await db.execute(
        select(
            KnowledgeChunk.content_hash,
            KnowledgeChunk.embedding,
            KnowledgeChunk.embedding_model,
        )
        .join(KnowledgeVersion, KnowledgeVersion.id == KnowledgeChunk.version_id)
        .where(
            KnowledgeVersion.document_id == document_id,
            KnowledgeChunk.content_hash == func.any(list(digests)),
            KnowledgeChunk.embedding.is_not(None),
        )
        .distinct(KnowledgeChunk.content_hash)
    )
    return {row.content_hash: (row.embedding, row.embedding_model) for row in rows}
