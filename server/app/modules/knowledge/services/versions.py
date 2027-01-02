"""Versions of a document: adding, trying again and opening the original."""

import hashlib
import uuid

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.object_storage.exceptions import ObjectNotFound
from app.modules.files.policies.access import FileActor
from app.modules.files.schemas.file import DownloadResponse
from app.modules.files.services.files import FileService
from app.modules.knowledge.constants import (
    FILE_PURPOSE,
    MAX_CORRECTION_CHARACTERS,
    MAX_FILE_BYTES,
    VersionStatus,
)
from app.modules.knowledge.models import KnowledgeDocument, KnowledgeVersion
from app.modules.knowledge.readers.editable import to_markdown
from app.modules.knowledge.readers.markdown import page_range
from app.modules.knowledge.repositories import documents as repo
from app.modules.knowledge.repositories import jobs
from app.modules.knowledge.services.common import MANAGE, audit, retrieve, write


async def retrieve_version(
    db: AsyncSession, document_id: uuid.UUID, version_id: uuid.UUID
) -> KnowledgeVersion:
    version = await repo.version(db, document_id, version_id)
    if version is None:
        raise HTTPException(404, "Version not found")
    return version


async def editable_text(
    db: AsyncSession, document_id: uuid.UUID, version_id: uuid.UUID
) -> str:
    """What was written, or the text that was read from a file."""
    row = await retrieve(db, document_id)
    version = await retrieve_version(db, row.id, version_id)
    return await _text_of(db, version)


async def _text_of(db: AsyncSession, version: KnowledgeVersion) -> str:
    if version.source_text is not None:
        return version.source_text
    if version.status != VersionStatus.READY:
        raise HTTPException(409, "The text can be changed after it has been read")
    if await repo.text_length(db, version.id) <= MAX_CORRECTION_CHARACTERS:
        text = to_markdown(await repo.stored_text(db, version.id))
        if len(text) <= MAX_CORRECTION_CHARACTERS:
            return text
    raise HTTPException(
        409,
        "This document is too long to correct here. Change the file and replace it.",
    )


async def check_correction(
    db: AsyncSession, document_id: uuid.UUID, version_id: uuid.UUID, content: str
) -> uuid.UUID:
    """Refuse a correction without changes or with impossible pages.

    Returns the version that holds the file.
    """
    version = await retrieve_version(db, document_id, version_id)
    if content == (await _text_of(db, version)).strip():
        raise HTTPException(409, "Nothing was changed")
    original = version
    if version.original_version_id:
        original = await retrieve_version(db, document_id, version.original_version_id)
    if original.file_id is None:
        raise HTTPException(422, "Only the text of a file can be corrected")
    last = max(
        (found[1] for line in content.split("\n") if (found := page_range(line))),
        default=0,
    )
    if last > (original.page_count or 0):
        raise HTTPException(422, "The text names a page that the file does not have")
    return original.id


async def add_version(
    files: FileService,
    actor: FileActor,
    row: KnowledgeDocument,
    *,
    file_id: uuid.UUID | None,
    content: str | None,
    original_version_id: uuid.UUID | None = None,
) -> KnowledgeVersion:
    """Caller holds the document lock and commits."""
    db = files.db
    if file_id:
        checksum = await _attach_file(files, actor, file_id)
    else:
        assert content is not None
        checksum = hashlib.sha256(content.encode()).hexdigest()
    latest = (await repo.latest_versions(db, [row.id])).get(row.id)
    if latest and latest.checksum_sha256 == checksum:
        raise HTTPException(409, "This is the same as the newest version")
    duplicate = await repo.same_content(db, checksum, exclude=row.id)
    if duplicate:
        raise HTTPException(
            409, f"This is already in the Knowledge Base as “{duplicate.title}”"
        )
    version = KnowledgeVersion(
        document_id=row.id,
        number=latest.number + 1 if latest else 1,
        file_id=file_id,
        source_text=content,
        original_version_id=original_version_id,
        checksum_sha256=checksum,
        created_by_user_id=actor.user_id,
    )
    db.add(version)
    await db.flush()
    await jobs.request_processing(db, row.id, version.id)
    return version


async def retry(
    db: AsyncSession, actor: FileActor, document_id: uuid.UUID, version_id: uuid.UUID
) -> None:
    actor.require(MANAGE)
    async with write(db):
        row = await retrieve(db, document_id, lock=True)
        version = await retrieve_version(db, row.id, version_id)
        if version.status != VersionStatus.FAILED:
            raise HTTPException(409, "Only a version that failed can be tried again")
        version.status = VersionStatus.PROCESSING
        version.error_code = None
        await jobs.request_processing(db, row.id, version.id)
        await audit(db, actor, row, "retried", {"version": version.number})


async def download(
    files: FileService, actor: FileActor, document_id: uuid.UUID, version_id: uuid.UUID
) -> DownloadResponse:
    row = await retrieve(files.db, document_id)
    version = await repo.version(files.db, row.id, version_id)
    if version and version.original_version_id:
        version = await repo.version(files.db, row.id, version.original_version_id)
    if version is None or version.file_id is None:
        raise HTTPException(404, "File not found")

    async def attached(file) -> bool:
        return file.id == version.file_id

    return await files.create_domain_download_url(
        version.file_id, actor=actor, authorize=attached
    )


async def _attach_file(files: FileService, actor: FileActor, file_id: uuid.UUID) -> str:
    file = await files.promote_file(actor, file_id, allowed_purposes={FILE_PURPOSE})
    if file.checksum_sha256:
        return file.checksum_sha256
    try:
        return await files.storage.checksum_sha256(
            file.bucket, file.object_key, etag=file.etag or "", max_bytes=MAX_FILE_BYTES
        )
    except ObjectNotFound:
        raise HTTPException(
            409, "The uploaded file is missing. Upload it again."
        ) from None
