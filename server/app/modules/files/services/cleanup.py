"""Retryable bounded cleanup. Successful storage deletes are recorded only after success."""

import uuid
from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.integrations.object_storage.base import ObjectStorageBackend
from app.integrations.object_storage.exceptions import (
    ObjectNotFound,
    ObjectStorageError,
)
from app.modules.files.constants import FileStatus, UploadStatus
from app.modules.files.models import File
from app.modules.files.repositories import files as files_repo
from app.modules.files.repositories import image_variants as image_variants_repo
from app.modules.files.services.common import audit, capture_file, mutation
from app.modules.files.services.validation import utcnow


@dataclass
class CleanupSummary:
    examined: int = 0
    purged: int = 0
    staging_cleaned: int = 0
    deferred: int = 0
    failed: int = 0


class FileCleanupService:
    def __init__(
        self, db: AsyncSession, settings: Settings, storage: ObjectStorageBackend
    ):
        self.db, self.settings, self.storage = db, settings, storage

    async def clean_file(
        self,
        file_id: uuid.UUID,
        *,
        allow_persistent_purge: bool = False,
        actor_id: uuid.UUID | None = None,
    ) -> tuple[bool, bool]:
        async with mutation(self.db):
            # SKIP LOCKED permits overlapping cron invocations without waiting on finalization.
            file = await self.db.scalar(
                select(File)
                .where(File.id == file_id)
                .with_for_update(skip_locked=True)
                .execution_options(populate_existing=True)
            )
            if file is None:
                return False, False
            upload = await files_repo.get_file_upload(self.db, file_id)
            now = utcnow()
            expired_file = (
                file.is_temporary
                and file.expires_at is not None
                and file.expires_at <= now
            )
            expired_upload = (
                upload is not None
                and upload.expires_at <= now
                and upload.status in {UploadStatus.INITIATED, UploadStatus.UPLOADING}
            )
            if expired_file or expired_upload:
                file.status = FileStatus.DELETED
                file.deleted_at = file.deleted_at or now
                if upload and upload.status in {
                    UploadStatus.INITIATED,
                    UploadStatus.UPLOADING,
                }:
                    upload.status = UploadStatus.EXPIRED
            purged = False
            staging_cleaned = False
            if (
                file.deleted_at
                and not file.purged_at
                and (file.is_temporary or allow_persistent_purge)
            ):
                if upload and upload.multipart_upload_id:
                    await self.storage.abort_multipart_upload(
                        file.bucket,
                        upload.upload_object_key,
                        upload.multipart_upload_id,
                    )
                variant = await image_variants_repo.get_image_variant(
                    self.db, file.id, lock=True
                )
                if variant is not None and variant.object_key:
                    await self.storage.delete_object(
                        file.bucket, variant.object_key, version_id=variant.version_id
                    )
                await self.storage.delete_object(
                    file.bucket, file.object_key, version_id=file.version_id
                )
                # version_id deletion removes that specific version, not merely a delete marker.
                file.purged_at = now
                await capture_file(self.db, file, actor_id, "FILE_PURGED")
                purged = True
                audit("file_purged", file.id)
            if upload and not upload.staging_cleaned_at:
                last_url = upload.last_presigned_expires_at or upload.expires_at
                safe_after = last_url + timedelta(
                    seconds=self.settings.file_cleanup_grace_seconds
                )
                # Pending single uploads must remain until the DB session expires, even if PUT URL expired.
                active = (
                    upload.status in {UploadStatus.INITIATED, UploadStatus.UPLOADING}
                    and upload.expires_at > now
                )
                if not active and safe_after <= now:
                    if upload.multipart_upload_id:
                        await self.storage.abort_multipart_upload(
                            file.bucket,
                            upload.upload_object_key,
                            upload.multipart_upload_id,
                        )
                    elif upload.upload_type == "MULTIPART":
                        # Recover a remote create whose provider ID was never committed.
                        orphans = await self.storage.list_multipart_uploads(
                            file.bucket, upload.upload_object_key, limit=100
                        )
                        for orphan in orphans:
                            if orphan.key == upload.upload_object_key:
                                await self.storage.abort_multipart_upload(
                                    file.bucket, orphan.key, orphan.upload_id
                                )
                    try:
                        staged = await self.storage.head_object(
                            file.bucket, upload.upload_object_key
                        )
                    except ObjectNotFound:
                        staged = None
                    await self.storage.delete_object(
                        file.bucket,
                        upload.upload_object_key,
                        version_id=staged.version_id if staged else None,
                    )
                    upload.staging_cleaned_at = now
                    staging_cleaned = True
                    audit("upload_staging_cleaned", file.id)
            return purged, staging_cleaned

    async def run(self, *, limit: int = 100) -> CleanupSummary:
        now = utcnow() - timedelta(seconds=self.settings.file_cleanup_grace_seconds)
        candidates = await files_repo.cleanup_candidates(self.db, now, limit=limit)
        await self.db.commit()
        summary = CleanupSummary()
        for file_id in candidates:
            summary.examined += 1
            try:
                purged, staged = await self.clean_file(file_id)
                summary.purged += int(purged)
                summary.staging_cleaned += int(staged)
                summary.deferred += int(not purged and not staged)
            except ObjectStorageError:
                await self.db.rollback()
                summary.failed += 1
                audit("file_cleanup_failed", file_id)
        return summary
