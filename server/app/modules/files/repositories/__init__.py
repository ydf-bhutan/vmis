"""Database-only queries; no storage calls or authorization."""

import uuid
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.files.constants import ImageVariantStatus
from app.modules.files.models import File, FileImageVariant, FileUploadSession
from app.shared import PaginationParams, paginate_statement


async def get_file(
    db: AsyncSession, file_id: uuid.UUID, *, lock: bool = False
) -> File | None:
    stmt = (
        select(File).where(File.id == file_id).execution_options(populate_existing=True)
    )
    return await db.scalar(stmt.with_for_update() if lock else stmt)


async def get_upload(
    db: AsyncSession, upload_id: uuid.UUID
) -> FileUploadSession | None:
    return await db.scalar(
        select(FileUploadSession)
        .where(FileUploadSession.id == upload_id)
        .execution_options(populate_existing=True)
    )


async def get_file_upload(
    db: AsyncSession, file_id: uuid.UUID
) -> FileUploadSession | None:
    return await db.scalar(
        select(FileUploadSession)
        .where(FileUploadSession.file_id == file_id)
        .execution_options(populate_existing=True)
    )


async def list_owned(
    db: AsyncSession, user_id: uuid.UUID, pagination: PaginationParams
):
    return await paginate_statement(
        db,
        select(File)
        .where(File.uploaded_by_user_id == user_id, File.deleted_at.is_(None))
        .order_by(File.created_at.desc(), File.id),
        pagination,
    )


async def cleanup_candidates(
    db: AsyncSession, now: datetime, *, limit: int
) -> list[uuid.UUID]:
    rows = await db.scalars(
        select(File.id)
        .outerjoin(FileUploadSession, FileUploadSession.file_id == File.id)
        .where(
            (
                File.is_temporary.is_(True)
                & (File.expires_at <= now)
                & File.purged_at.is_(None)
            )
            | (
                (File.status == "DELETED")
                & File.is_temporary.is_(True)
                & File.purged_at.is_(None)
            )
            | (
                FileUploadSession.staging_cleaned_at.is_(None)
                & (
                    func.coalesce(
                        FileUploadSession.last_presigned_expires_at,
                        FileUploadSession.expires_at,
                    )
                    <= now
                )
                & FileUploadSession.status.not_in(["INITIATED", "UPLOADING"])
            )
            | (FileUploadSession.expires_at <= now)
            & FileUploadSession.status.in_(["INITIATED", "UPLOADING"])
        )
        .order_by(File.created_at, File.id)
        .limit(limit)
    )
    return list(rows)


async def enqueue_image_variant(db: AsyncSession, file_id: uuid.UUID) -> None:
    """Idempotent: re-promoting a file never resets an existing job or result."""
    await db.execute(
        insert(FileImageVariant)
        .values(file_id=file_id)
        .on_conflict_do_nothing(index_elements=[FileImageVariant.file_id])
    )


async def get_image_variant(
    db: AsyncSession, file_id: uuid.UUID, *, lock: bool = False
) -> FileImageVariant | None:
    stmt = (
        select(FileImageVariant)
        .where(FileImageVariant.file_id == file_id)
        .execution_options(populate_existing=True)
    )
    return await db.scalar(stmt.with_for_update() if lock else stmt)


async def get_ready_image_variant(
    db: AsyncSession, file_id: uuid.UUID
) -> FileImageVariant | None:
    return await db.scalar(
        select(FileImageVariant).where(
            FileImageVariant.file_id == file_id,
            FileImageVariant.status == ImageVariantStatus.READY,
        )
    )
