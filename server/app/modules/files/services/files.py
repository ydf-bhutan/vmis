"""Application file lifecycle; storage implementation remains behind its Protocol."""

import math
import uuid
from collections.abc import Awaitable, Callable
from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.integrations.object_storage import ObjectStorageBackend, get_object_storage
from app.integrations.object_storage.base import ObjectInfo
from app.integrations.object_storage.exceptions import (
    ObjectNotFound,
    ObjectStorageError,
)
from app.modules.files.constants import FileStatus, ScanStatus, UploadStatus, UploadType
from app.modules.files.models import File, FileUploadSession
from app.modules.files.policies.access import FileActor, require_file_access
from app.modules.files.policies.uploads import UploadPolicyRegistry
from app.modules.files.repositories import files as files_repo
from app.modules.files.repositories import image_variants as image_variants_repo
from app.modules.files.schemas.file import (
    DownloadResponse,
    MultipartComplete,
    PartUrlResponse,
    UploadCreate,
    UploadResponse,
)
from app.modules.files.services.common import audit, capture_file, mutation
from app.modules.files.services.image_variants import (
    is_variant_candidate,
    variant_filename,
)
from app.modules.files.services.scanning import (
    ClamAVScanner,
    FileScanner,
    UnconfiguredScanner,
    require_approved_scan,
)
from app.modules.files.services.uploads import allocate_upload
from app.modules.files.services.validation import (
    content_disposition,
    utcnow,
    validate_request,
)
from app.modules.files.services.verification import verify_object

SENSITIVE_PURPOSES = {
    "GUARDIAN_CONSENT",
    "ORGANIZATION_DOCUMENT",
    "COORDINATOR_DOCUMENT",
    "PORTFOLIO_EVIDENCE",
    "PROGRAMME_REPORT_PDF",
    "ORGANIZATION_REGISTRATION_CERTIFICATE",
}


class FileService:
    def __init__(
        self,
        db: AsyncSession,
        settings: Settings,
        storage: ObjectStorageBackend | None = None,
        *,
        policies: UploadPolicyRegistry | None = None,
        scanner: FileScanner | None = None,
    ):
        self.db = db
        self.settings = settings
        self._storage = storage
        self.policies = policies or UploadPolicyRegistry(settings)
        self.scanner: FileScanner = scanner or (
            ClamAVScanner(
                settings.clamav_host,
                settings.clamav_port,
                settings.clamav_timeout_seconds,
            )
            if settings.clamav_host
            else UnconfiguredScanner()
        )

    @property
    def scanning_required(self) -> bool:
        return (
            self.settings.app_env == "production"
            or self.settings.clamav_host is not None
        )

    async def ensure_clean_for_read(self, file: File, info: ObjectInfo) -> None:
        if file.version_id is not None and file.version_id != info.version_id:
            raise HTTPException(409, "Verified file version has changed")
        if not self.scanning_required or file.scan_status == ScanStatus.CLEAN:
            return
        status = (
            file.scan_status
            if file.scan_status == ScanStatus.INFECTED
            else await self.scanner.scan(file, self.storage, file.object_key, info)
        )
        require_approved_scan(status, allow_unconfigured=False)

    @property
    def storage(self) -> ObjectStorageBackend:
        if self._storage is None:
            self._storage = get_object_storage()
        return self._storage

    async def _file(
        self,
        file_id: uuid.UUID,
        actor: FileActor,
        *,
        operation: str = "view",
        lock: bool = False,
    ) -> File:
        file = await files_repo.get_file(self.db, file_id, lock=lock)
        if file is None:
            raise HTTPException(404, "File not found")
        try:
            require_file_access(actor, file, operation=operation)
        except HTTPException:
            audit("file_access_denied", file.id, actor.user_id)
            raise
        return file

    async def _upload(
        self, session_id: uuid.UUID, actor: FileActor, *, lock: bool = True
    ) -> tuple[File, FileUploadSession]:
        upload = await files_repo.get_upload(self.db, session_id)
        if upload is None:
            raise HTTPException(404, "Upload session not found")
        # All file writers and cleanup lock the file first, then reload session state.
        file = await self._file(upload.file_id, actor, operation="upload", lock=lock)
        upload = await files_repo.get_upload(self.db, session_id)
        assert upload
        return file, upload

    async def _active_upload(
        self, file: File, upload: FileUploadSession, expected_type: UploadType
    ) -> None:
        if upload.upload_type != expected_type:
            raise HTTPException(409, "Use the endpoint matching this upload type")
        if (
            upload.status not in {UploadStatus.INITIATED, UploadStatus.UPLOADING}
            or file.deleted_at
        ):
            raise HTTPException(409, "Upload session is no longer active")
        if upload.expires_at <= utcnow():
            upload.status = UploadStatus.EXPIRED
            file.status = FileStatus.FAILED
            await self.db.commit()
            raise HTTPException(409, "Upload session has expired")

    async def create_upload(
        self, actor: FileActor, data: UploadCreate, *, force_multipart: bool = False
    ) -> UploadResponse:
        actor.require("files.upload")
        policy = self.policies.get(data.purpose)
        filename, extension = validate_request(data, policy, self.settings)
        multipart = (
            force_multipart
            or data.size_bytes >= self.settings.multipart_upload_threshold_bytes
        )
        if multipart and not policy.allow_multipart:
            raise HTTPException(
                422, "Multipart uploads are not allowed for this purpose"
            )
        parts = math.ceil(data.size_bytes / self.settings.multipart_part_size_bytes)
        if multipart and parts > self.settings.multipart_max_parts:
            raise HTTPException(413, "Upload requires too many multipart parts")
        bucket = self.settings.s3_private_bucket
        if not bucket:
            raise HTTPException(503, "Private file storage is not configured")
        await self.storage.health_check(bucket)
        # Commit durable references before any external object/session side effect.
        file, session = await allocate_upload(
            self.db,
            self.settings,
            actor,
            data,
            policy,
            filename,
            extension,
            bucket,
            multipart=multipart,
        )
        file_id, upload_id, staging_key = file.id, session.id, session.upload_object_key
        provider_id = None
        try:
            metadata = {"file-id": str(file.id)}
            url = None
            async with mutation(self.db):
                await files_repo.get_file(self.db, file.id, lock=True)
                if multipart:
                    provider_id = await self.storage.initiate_multipart_upload(
                        bucket, staging_key, data.content_type, metadata
                    )
                    session.multipart_upload_id = provider_id
                else:
                    url = await self.storage.generate_presigned_put_url(
                        bucket,
                        staging_key,
                        data.content_type,
                        metadata,
                        self.settings.s3_presigned_upload_ttl_seconds,
                    )
                session.status = UploadStatus.UPLOADING
        except BaseException:
            await self.db.rollback()
            if provider_id:
                try:
                    await self.storage.abort_multipart_upload(
                        bucket, staging_key, provider_id
                    )
                except ObjectStorageError:
                    audit("multipart_compensation_pending", file_id, actor.user_id)
            # Initialization failures remain queryable and cleanable by their durable IDs.
            failed_file = await files_repo.get_file(self.db, file_id, lock=True)
            failed_session = await files_repo.get_upload(self.db, upload_id)
            if failed_file and failed_session:
                failed_file.status = FileStatus.FAILED
                failed_session.status = UploadStatus.FAILED
                await self.db.commit()
            raise
        headers = (
            {}
            if multipart
            else {"Content-Type": data.content_type, "x-amz-meta-file-id": str(file_id)}
        )
        if not multipart and self.settings.s3_server_side_encryption:
            headers["x-amz-server-side-encryption"] = (
                self.settings.s3_server_side_encryption
            )
        audit(
            "upload_initiated",
            file_id,
            actor.user_id,
            upload_session_id=str(upload_id),
            upload_type=session.upload_type.value,
        )
        return UploadResponse(
            file_id=file_id,
            upload_session_id=upload_id,
            upload_type=session.upload_type,
            upload_method=None if multipart else "PUT",
            upload_url=url,
            required_headers=headers,
            expires_at=session.last_presigned_expires_at or session.expires_at,
            session_expires_at=session.expires_at,
            max_size_bytes=policy.max_size_bytes,
            part_size_bytes=session.part_size_bytes,
            total_parts=session.expected_parts,
        )

    async def create_part_upload_url(
        self, actor: FileActor, session_id: uuid.UUID, part_number: int
    ) -> PartUrlResponse:
        async with mutation(self.db):
            file, upload = await self._upload(session_id, actor)
            await self._active_upload(file, upload, UploadType.MULTIPART)
            if (
                not upload.multipart_upload_id
                or not upload.expected_parts
                or not upload.part_size_bytes
            ):
                raise HTTPException(409, "Multipart session is not initialized")
            if part_number < 1 or part_number > upload.expected_parts:
                raise HTTPException(422, "Part number is outside the expected range")
            now = utcnow()
            ttl = min(
                self.settings.s3_presigned_upload_ttl_seconds,
                int((upload.expires_at - now).total_seconds()),
            )
            if ttl < 1:
                raise HTTPException(409, "Upload session has expired")
            url = await self.storage.generate_presigned_upload_part_url(
                file.bucket,
                upload.upload_object_key,
                upload.multipart_upload_id,
                part_number,
                ttl,
            )
            expiry = now + timedelta(seconds=ttl)
            upload.last_presigned_expires_at = max(
                upload.last_presigned_expires_at or expiry, expiry
            )
            upload.staging_cleaned_at = None
            size = min(
                upload.part_size_bytes,
                upload.expected_size_bytes - (part_number - 1) * upload.part_size_bytes,
            )
        return PartUrlResponse(
            upload_session_id=session_id,
            part_number=part_number,
            size_bytes=size,
            upload_url=url,
            expires_at=expiry,
        )

    async def _complete_parts(
        self, file: File, upload: FileUploadSession, data: MultipartComplete
    ) -> None:
        expected = upload.expected_parts or 0
        if [p.part_number for p in data.parts] != list(range(1, expected + 1)):
            raise HTTPException(422, "Supply every expected part in order")
        if not upload.multipart_upload_id or not upload.part_size_bytes:
            raise HTTPException(409, "Multipart session is not initialized")
        stored = await self.storage.list_multipart_parts(
            file.bucket, upload.upload_object_key, upload.multipart_upload_id
        )
        if len(stored) != expected:
            raise HTTPException(409, "Uploaded part count does not match the session")
        for actual, submitted in zip(stored, data.parts, strict=True):
            expected_size = min(
                upload.part_size_bytes,
                upload.expected_size_bytes
                - (actual.part_number - 1) * upload.part_size_bytes,
            )
            if (
                actual.part_number != submitted.part_number
                or actual.etag.strip('"') != submitted.etag.strip('"')
                or actual.size_bytes != expected_size
            ):
                raise HTTPException(
                    409, "Uploaded part identity, ETag or size does not match"
                )
        await self.storage.complete_multipart_upload(
            file.bucket, upload.upload_object_key, upload.multipart_upload_id, stored
        )

    async def complete_upload(
        self,
        actor: FileActor,
        session_id: uuid.UUID,
        *,
        multipart: MultipartComplete | None = None,
    ) -> File:
        async with mutation(self.db):
            file, upload = await self._upload(session_id, actor)
            expected_type = (
                UploadType.MULTIPART if multipart is not None else UploadType.SINGLE
            )
            if upload.upload_type != expected_type:
                raise HTTPException(409, "Use the endpoint matching this upload type")
            if (
                upload.status == UploadStatus.COMPLETED
                and file.status == FileStatus.READY
                and not file.deleted_at
            ):
                return file
            await self._active_upload(file, upload, expected_type)
            policy = self.policies.get(file.purpose)
            # Recovery: a previous publication may have succeeded before its DB commit failed.
            final_exists = True
            try:
                await self.storage.head_object(file.bucket, file.object_key)
            except ObjectNotFound:
                final_exists = False
            if not final_exists and multipart is not None:
                try:
                    # If provider completion already succeeded, validate the known staging object.
                    await self.storage.head_object(
                        file.bucket, upload.upload_object_key
                    )
                except ObjectNotFound:
                    await self._complete_parts(file, upload, multipart)
            file.status = FileStatus.UPLOADED
            await self.db.flush()
            file.status = FileStatus.VALIDATING
            await self.db.flush()
            source = file.object_key if final_exists else upload.upload_object_key
            try:
                verified = await verify_object(
                    self.storage,
                    file,
                    upload,
                    source,
                    policy,
                    self.settings,
                    self.scanner if final_exists else UnconfiguredScanner(),
                )
                if not final_exists:
                    await self.storage.copy_object(
                        file.bucket, source, file.object_key, etag=verified.info.etag
                    )
                    # Persist the identity of a rejected publication for version-aware cleanup.
                    file.version_id = (
                        await self.storage.head_object(file.bucket, file.object_key)
                    ).version_id
                    # Verify the immutable bytes again; ETags alone are not cryptographic proofs.
                    verified = await verify_object(
                        self.storage,
                        file,
                        upload,
                        file.object_key,
                        policy,
                        self.settings,
                        self.scanner,
                    )
                require_approved_scan(
                    verified.scan_status, allow_unconfigured=not self.scanning_required
                )
            except ObjectNotFound:
                raise HTTPException(
                    409, "Upload object is missing; PUT the file before completing"
                ) from None
            except HTTPException as exc:
                if exc.status_code == 422:
                    file.status = FileStatus.REJECTED
                    upload.status = UploadStatus.FAILED
                    await capture_file(
                        self.db,
                        file,
                        actor.user_id,
                        "FILE_UPLOAD_REJECTED",
                        reason_code="VALIDATION_FAILED",
                    )
                    await self.db.commit()
                    audit("upload_rejected", file.id, actor.user_id)
                raise
            published = verified.info
            file.status = FileStatus.READY
            file.detected_mime_type = verified.detected_mime
            file.size_bytes = published.size_bytes
            file.checksum_sha256 = verified.checksum
            file.scan_status = verified.scan_status
            file.etag = published.etag
            file.version_id = published.version_id
            file.verified_at = utcnow()
            file.expires_at = file.verified_at + timedelta(
                hours=self.settings.file_temporary_ttl_hours
            )
            upload.status = UploadStatus.COMPLETED
            upload.completed_at = file.verified_at
            await capture_file(self.db, file, actor.user_id, "FILE_UPLOAD_VERIFIED")
        audit(
            "upload_completed",
            file.id,
            actor.user_id,
            scan_status=file.scan_status.value,
        )
        return file

    async def abort_multipart_upload(
        self, actor: FileActor, session_id: uuid.UUID
    ) -> File:
        async with mutation(self.db):
            file, upload = await self._upload(session_id, actor)
            if upload.upload_type != UploadType.MULTIPART:
                raise HTTPException(409, "Not a multipart upload session")
            if upload.status == UploadStatus.ABORTED:
                return file
            if upload.status == UploadStatus.COMPLETED:
                raise HTTPException(409, "Completed uploads cannot be aborted")
            if upload.multipart_upload_id:
                await self.storage.abort_multipart_upload(
                    file.bucket, upload.upload_object_key, upload.multipart_upload_id
                )
            upload.status = UploadStatus.ABORTED
            upload.aborted_at = utcnow()
            file.status = FileStatus.FAILED
        audit("multipart_aborted", file.id, actor.user_id)
        return file

    async def get_file_metadata(self, actor: FileActor, file_id: uuid.UUID) -> File:
        file = await self._file(file_id, actor)
        if file.deleted_at:
            raise HTTPException(404, "File not found")
        if file.purpose in SENSITIVE_PURPOSES:
            async with mutation(self.db):
                await capture_file(
                    self.db, file, actor.user_id, "FILE_METADATA_ACCESSED"
                )
        audit("file_metadata_accessed", file.id, actor.user_id)
        return file

    def require_ready(self, file: File) -> None:
        if file.status != FileStatus.READY or file.deleted_at:
            raise HTTPException(409, "File is not ready")
        if file.is_temporary and (not file.expires_at or file.expires_at <= utcnow()):
            raise HTTPException(409, "Temporary file has expired")

    async def _download(self, file: File, *, preview: bool = False) -> DownloadResponse:
        self.require_ready(file)
        try:
            info = await self.storage.head_object(file.bucket, file.object_key)
        except ObjectNotFound:
            audit("file_integrity_missing", file.id)
            raise HTTPException(
                409, "Verified file object is missing; contact an administrator"
            ) from None
        if (
            info.etag != file.etag
            or info.size_bytes != file.size_bytes
            or info.metadata.get("file-id") != str(file.id)
        ):
            audit("file_integrity_changed", file.id)
            raise HTTPException(
                409, "Verified file object has changed; contact an administrator"
            )
        policy = self.policies.get(file.purpose)
        inline = policy.download_disposition == "inline"
        if preview:
            resource_pdf = (
                file.purpose == "RESOURCE_ATTACHMENT"
                and file.detected_mime_type == "application/pdf"
            )
            document_preview = file.purpose in {
                "ANNOUNCEMENT_ATTACHMENT",
                "COORDINATOR_PUBLIC_PORTRAIT",
                "GUARDIAN_CONSENT",
                "PORTFOLIO_EVIDENCE",
                "COORDINATOR_DOCUMENT",
                "PROGRAMME_REPORT_PDF",
            } and file.detected_mime_type in {
                "application/pdf",
                "image/jpeg",
                "image/png",
            }
            if not (resource_pdf or document_preview):
                raise HTTPException(422, "This file cannot be previewed")
            inline = True
        inline_types = (
            policy.allowed_mime_types
            if file.purpose == "BADGE_ARTWORK"
            else {"image/jpeg", "image/png"}
        )
        validation_key = (
            "badge_artwork_validated"
            if file.purpose == "BADGE_ARTWORK"
            else "avatar_validated"
        )
        if (
            inline
            and not preview
            and (
                file.detected_mime_type not in inline_types
                or not file.attributes
                or file.attributes.get(validation_key) is not True
            )
        ):
            raise HTTPException(409, "Image has not been verified for inline display")
        await self.ensure_clean_for_read(file, info)
        now = utcnow()
        ttl = self.settings.s3_presigned_download_ttl_seconds
        if file.is_temporary and file.expires_at:
            ttl = min(ttl, int((file.expires_at - now).total_seconds()))
        if ttl < 1:
            raise HTTPException(409, "Temporary file has expired")
        if inline and not preview and is_variant_candidate(file):
            optimized = await self._variant_download(file, ttl)
            if optimized is not None:
                return DownloadResponse(
                    file_id=file.id,
                    download_url=optimized,
                    expires_at=now + timedelta(seconds=ttl),
                )
        url = await self.storage.generate_presigned_get_url(
            file.bucket,
            file.object_key,
            content_disposition(
                file.original_filename,
                inline=inline,
            ),
            ttl,
            version_id=file.version_id,
            response_content_type=(
                file.detected_mime_type or "application/octet-stream"
            )
            if inline
            else "application/octet-stream",
        )
        return DownloadResponse(
            file_id=file.id, download_url=url, expires_at=now + timedelta(seconds=ttl)
        )

    async def _variant_download(self, file: File, ttl: int) -> str | None:
        """Optimized display image when ready and intact; None means use the original."""
        variant = await image_variants_repo.get_ready_image_variant(self.db, file.id)
        if variant is None or not variant.object_key or not variant.mime_type:
            return None
        try:
            info = await self.storage.head_object(file.bucket, variant.object_key)
        except ObjectStorageError:
            audit("image_variant_unavailable", file.id)
            return None
        if (
            info.etag != variant.etag
            or info.size_bytes != variant.size_bytes
            or info.metadata.get("file-id") != str(file.id)
        ):
            audit("image_variant_integrity_changed", file.id)
            return None
        return await self.storage.generate_presigned_get_url(
            file.bucket,
            variant.object_key,
            content_disposition(variant_filename(file.original_filename), inline=True),
            ttl,
            version_id=variant.version_id,
            response_content_type=variant.mime_type,
        )

    async def create_download_url(
        self, actor: FileActor, file_id: uuid.UUID
    ) -> DownloadResponse:
        async with mutation(self.db):
            file = await self._file(file_id, actor, lock=True)
            response = await self._download(file)
            if file.visibility.value == "PRIVATE":
                await capture_file(self.db, file, actor.user_id, "FILE_LINK_ISSUED")
        audit("download_authorized", file_id, actor.user_id)
        return response

    async def create_domain_download_url(
        self,
        file_id: uuid.UUID,
        *,
        actor: FileActor | None,
        authorize: Callable[[File], Awaitable[bool]],
        preview: bool = False,
    ) -> DownloadResponse:
        """Internal only: the domain must authorize this exact file, even anonymously."""
        file = await files_repo.get_file(self.db, file_id, lock=True)
        if file is None or not await authorize(file):
            raise HTTPException(404, "File not found")
        result = await self._download(file, preview=preview)
        if actor and (
            file.purpose in SENSITIVE_PURPOSES
            or file.purpose in {"GENERAL_PRIVATE_DOCUMENT", "GENERAL_PRIVATE_IMAGE"}
        ):
            async with mutation(self.db):
                await capture_file(
                    self.db,
                    file,
                    actor.user_id,
                    "FILE_PREVIEW_LINK_ISSUED" if preview else "FILE_LINK_ISSUED",
                )
        audit("domain_download_authorized", file_id, actor.user_id if actor else None)
        return result

    async def require_attachable_file(
        self, actor: FileActor, file_id: uuid.UUID, *, allowed_purposes: set[str]
    ) -> File:
        file = await self._file(file_id, actor, lock=True)
        # Generic attachment ownership cannot be bypassed by a broad view_all grant.
        if file.uploaded_by_user_id != actor.user_id:
            raise HTTPException(404, "File not found")
        self.require_ready(file)
        if file.purpose not in allowed_purposes:
            raise HTTPException(422, "File purpose is not valid for this attachment")
        return file

    async def promote_file(
        self, actor: FileActor, file_id: uuid.UUID, *, allowed_purposes: set[str]
    ) -> File:
        """Caller commits this change in the SAME transaction as its domain reference."""
        file = await self.require_attachable_file(
            actor, file_id, allowed_purposes=allowed_purposes
        )
        if file.is_temporary:
            await capture_file(self.db, file, actor.user_id, "FILE_PROMOTED")
        file.is_temporary = False
        file.expires_at = None
        if self.settings.file_image_variants_enabled and is_variant_candidate(file):
            # Same transaction as the domain reference: attached images always get a job.
            await image_variants_repo.enqueue_image_variant(self.db, file.id)
        await self.db.flush()
        audit("file_promoted", file.id, actor.user_id)
        return file

    async def soft_delete_file(self, actor: FileActor, file_id: uuid.UUID) -> File:
        async with mutation(self.db):
            file = await self._file(file_id, actor, operation="delete", lock=True)
            if file.deleted_at:
                return file
            if not file.is_temporary:
                raise HTTPException(
                    409, "Attached files require domain-managed deletion"
                )
            file.status = FileStatus.DELETED
            file.deleted_at = utcnow()
            upload = await files_repo.get_file_upload(self.db, file.id)
            if upload and upload.status in {
                UploadStatus.INITIATED,
                UploadStatus.UPLOADING,
            }:
                upload.status = UploadStatus.ABORTED
                upload.aborted_at = file.deleted_at
            await capture_file(self.db, file, actor.user_id, "FILE_SOFT_DELETED")
        # Physical purge is an explicit administrative/cleanup operation.
        audit("file_soft_deleted", file.id, actor.user_id)
        return file

    async def purge_file(self, actor: FileActor, file_id: uuid.UUID) -> File:
        actor.require("files.manage")
        from app.modules.files.services.cleanup import FileCleanupService

        file = await self._file(file_id, actor, operation="manage")
        if not file.is_temporary:
            raise HTTPException(
                409,
                "Attached files require domain retention authorization before purge",
            )
        if not file.deleted_at:
            raise HTTPException(409, "Soft delete the file before physical purge")
        await self.db.rollback()
        await FileCleanupService(self.db, self.settings, self.storage).clean_file(
            file_id, actor_id=actor.user_id
        )
        file = await self._file(file_id, actor, operation="manage")
        audit("file_purge_requested", file_id, actor.user_id)
        return file
