"""Create, change, publish and remove documents."""

import uuid
from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.files.constants import FileStatus
from app.modules.files.policies.access import FileActor
from app.modules.files.services.files import FileService
from app.modules.knowledge.constants import DocumentStatus, Kind, VersionStatus
from app.modules.knowledge.models import (
    KnowledgeDocument,
    KnowledgeDocumentRole,
    KnowledgeVersion,
)
from app.modules.knowledge.repositories import documents as repo
from app.modules.knowledge.repositories import jobs
from app.modules.knowledge.schemas.document import (
    Audience,
    CorrectionCreate,
    DocumentCreate,
    DocumentUpdate,
    VersionCreate,
)
from app.modules.knowledge.services.common import MANAGE, audit, retrieve, write
from app.modules.knowledge.services.versions import (
    add_version,
    check_correction,
    retrieve_version,
)


async def create(
    files: FileService, actor: FileActor, data: DocumentCreate
) -> uuid.UUID:
    actor.require(MANAGE)
    db = files.db
    async with write(db):
        row = KnowledgeDocument(
            title=data.title,
            category=data.category,
            kind=Kind.FILE if data.file_id else Kind.ARTICLE,
            review_date=data.review_date,
            created_by_user_id=actor.user_id,
            updated_by_user_id=actor.user_id,
        )
        db.add(row)
        await db.flush()
        roles = await _set_audience(db, row, data)
        await add_version(files, actor, row, file_id=data.file_id, content=data.content)
        await audit(
            db,
            actor,
            row,
            "created",
            {
                "kind": row.kind,
                "category": row.category,
                "access_all": row.access_all,
                "roles": roles,
            },
        )
    return row.id


async def update(
    db: AsyncSession, actor: FileActor, document_id: uuid.UUID, data: DocumentUpdate
) -> None:
    actor.require(MANAGE)
    async with write(db):
        row = await _editable(db, document_id)
        previous_roles = {item.role_id for item in row.roles}
        before = {
            "name": row.title,
            "category": row.category,
            "access_all": row.access_all,
            "roles": sorted((await repo.role_names(db, previous_roles)).values()),
        }
        changed = {"review_date"} if row.review_date != data.review_date else set()
        row.title = data.title
        row.category = data.category
        row.review_date = data.review_date
        row.updated_by_user_id = actor.user_id
        after = {
            "name": row.title,
            "category": row.category,
            "roles": await _set_audience(db, row, data),
            "access_all": row.access_all,
        }
        differing = sorted(key for key in before if before[key] != after[key])
        if "name" in differing:
            # Every searchable piece starts with the title, so they are rebuilt.
            for version in await repo.versions(db, row.id):
                if version.status != VersionStatus.FAILED:
                    await jobs.request_processing(db, row.id, version.id)
        if differing or changed:
            await audit(
                db,
                actor,
                row,
                "updated",
                {
                    "changed_fields": sorted({*differing, *changed}),
                    "before": {key: before[key] for key in differing},
                    "after": {key: after[key] for key in differing},
                },
            )


async def replace(
    files: FileService,
    actor: FileActor,
    document_id: uuid.UUID,
    data: VersionCreate,
) -> None:
    """Add a newer version. The published one keeps answering until it is replaced."""
    actor.require(MANAGE)
    db = files.db
    async with write(db):
        row = await _editable(db, document_id)
        if (row.kind == Kind.FILE) != (data.file_id is not None):
            raise HTTPException(
                422, "Replace a file with a file, and an article with article text"
            )
        if data.expected_version_id:
            await _require_latest(db, row, data.expected_version_id)
        version = await add_version(
            files, actor, row, file_id=data.file_id, content=data.content
        )
        row.updated_by_user_id = actor.user_id
        row.updated_at = datetime.now(UTC)
        await audit(db, actor, row, "version_added", {"version": version.number})


async def correct(
    files: FileService,
    actor: FileActor,
    document_id: uuid.UUID,
    version_id: uuid.UUID,
    data: CorrectionCreate,
) -> None:
    """Save corrected text of a file as a newer version. The file itself stays."""
    actor.require(MANAGE)
    db = files.db
    async with write(db):
        row = await _editable(db, document_id)
        if row.kind != Kind.FILE:
            raise HTTPException(422, "Change the text of an article by editing it")
        await _require_latest(db, row, data.expected_version_id)
        original = await check_correction(db, row.id, version_id, data.content)
        version = await add_version(
            files,
            actor,
            row,
            file_id=None,
            content=data.content,
            original_version_id=original,
        )
        row.updated_by_user_id = actor.user_id
        row.updated_at = datetime.now(UTC)
        await audit(db, actor, row, "text_corrected", {"version": version.number})


async def publish(
    db: AsyncSession,
    actor: FileActor,
    document_id: uuid.UUID,
    version_id: uuid.UUID,
) -> None:
    actor.require(MANAGE)
    async with write(db):
        row = await _editable(db, document_id)
        version = await retrieve_version(db, row.id, version_id)
        if version.status != VersionStatus.READY:
            raise HTTPException(409, "This version is not ready to publish")
        if row.published_version_id == version.id:
            return
        previous = row.status
        row.published_version_id = version.id
        row.status = DocumentStatus.PUBLISHED
        row.published_at = datetime.now(UTC)
        row.updated_by_user_id = actor.user_id
        await jobs.request_indexing(db, row.id)
        await audit(
            db,
            actor,
            row,
            "published",
            {"from": previous, "to": row.status, "version": version.number},
        )


async def archive(db: AsyncSession, actor: FileActor, document_id: uuid.UUID) -> None:
    actor.require(MANAGE)
    async with write(db):
        row = await _editable(db, document_id)
        await _change_status(db, actor, row, "archived", DocumentStatus.ARCHIVED)


async def restore(db: AsyncSession, actor: FileActor, document_id: uuid.UUID) -> None:
    actor.require(MANAGE)
    async with write(db):
        row = await retrieve(db, document_id, lock=True)
        if row.status != DocumentStatus.ARCHIVED:
            raise HTTPException(409, "Only an archived document can be restored")
        await _change_status(
            db,
            actor,
            row,
            "restored",
            DocumentStatus.PUBLISHED
            if row.published_version_id
            else DocumentStatus.DRAFT,
        )


async def remove(files: FileService, actor: FileActor, document_id: uuid.UUID) -> None:
    """Delete the text and files. The title stays for the audit log."""
    actor.require(MANAGE)
    db = files.db
    async with write(db):
        row = await retrieve(db, document_id, lock=True)
        now = datetime.now(UTC)
        versions = await repo.versions(db, row.id)
        for file in (
            await repo.files(db, [item.file_id for item in versions])
        ).values():
            # The regular file clean-up then removes the stored object.
            file.status = FileStatus.DELETED
            file.deleted_at = now
            file.is_temporary = True
            file.expires_at = now
        previous = row.status
        row.published_version_id = None
        row.status = DocumentStatus.ARCHIVED
        row.deleted_at = now
        row.updated_by_user_id = actor.user_id
        await db.flush()
        await db.execute(
            delete(KnowledgeVersion).where(KnowledgeVersion.document_id == row.id)
        )
        await jobs.request_indexing(db, row.id)
        await audit(db, actor, row, "deleted", {"status": previous})


async def _editable(db: AsyncSession, document_id: uuid.UUID) -> KnowledgeDocument:
    row = await retrieve(db, document_id, lock=True)
    if row.status == DocumentStatus.ARCHIVED:
        raise HTTPException(409, "Restore the document before changing it")
    return row


async def _require_latest(
    db: AsyncSession, row: KnowledgeDocument, version_id: uuid.UUID
) -> None:
    latest = (await repo.latest_versions(db, [row.id]))[row.id]
    if latest.id != version_id:
        raise HTTPException(
            409, "Someone else has saved a newer version. Reload to see it."
        )


async def _change_status(
    db: AsyncSession,
    actor: FileActor,
    row: KnowledgeDocument,
    action: str,
    status: DocumentStatus,
) -> None:
    previous = row.status
    row.status = status
    row.updated_by_user_id = actor.user_id
    await jobs.request_indexing(db, row.id)
    await audit(db, actor, row, action, {"from": previous, "to": row.status})


async def _set_audience(
    db: AsyncSession, row: KnowledgeDocument, data: Audience
) -> list[str]:
    """Replace who may get answers, and return the role names for the audit log."""
    available = {role.id: role.name for role in await repo.audience_roles(db)}
    if not set(data.role_ids) <= available.keys():
        raise HTTPException(422, "One or more selected roles are not available")
    row.access_all = data.access_all
    await db.execute(
        delete(KnowledgeDocumentRole).where(KnowledgeDocumentRole.document_id == row.id)
    )
    db.add_all(
        KnowledgeDocumentRole(document_id=row.id, role_id=role_id)
        for role_id in data.role_ids
    )
    return sorted(available[role_id] for role_id in data.role_ids)
