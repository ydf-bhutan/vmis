"""Allocate durable upload identities before external storage operations."""

import math
import uuid
from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.modules.files.constants import UploadType
from app.modules.files.models import File, FileUploadSession
from app.modules.files.policies.access import FileActor
from app.modules.files.policies.uploads import UploadPolicy
from app.modules.files.schemas.file import UploadCreate
from app.modules.files.services.validation import object_keys, utcnow


async def allocate_upload(
    db: AsyncSession,
    settings: Settings,
    actor: FileActor,
    data: UploadCreate,
    policy: UploadPolicy,
    filename: str,
    extension: str,
    bucket: str,
    *,
    multipart: bool,
) -> tuple[File, FileUploadSession]:
    collision_constraints = {
        "files_pkey",
        "file_upload_sessions_pkey",
        "uq_files_bucket_key",
        "file_upload_sessions_file_id_key",
        "file_upload_sessions_upload_object_key_key",
    }
    for _ in range(3):
        now = utcnow()
        file_id, upload_id = uuid.uuid4(), uuid.uuid4()
        final_key, staging_key = object_keys(
            settings.app_env, policy.purpose, file_id, upload_id, now
        )
        file = File(
            id=file_id,
            bucket=bucket,
            object_key=final_key,
            original_filename=filename,
            mime_type=data.content_type,
            extension=extension,
            purpose=policy.purpose,
            uploaded_by_user_id=actor.user_id,
            expires_at=now + timedelta(hours=settings.file_temporary_ttl_hours),
        )
        upload = FileUploadSession(
            id=upload_id,
            file_id=file_id,
            upload_type=UploadType.MULTIPART if multipart else UploadType.SINGLE,
            upload_object_key=staging_key,
            expected_size_bytes=data.size_bytes,
            expected_mime_type=data.content_type,
            expected_checksum_sha256=data.checksum_sha256,
            part_size_bytes=settings.multipart_part_size_bytes if multipart else None,
            expected_parts=math.ceil(
                data.size_bytes / settings.multipart_part_size_bytes
            )
            if multipart
            else None,
            created_by_user_id=actor.user_id,
            expires_at=now
            + timedelta(seconds=settings.file_upload_session_ttl_seconds),
            last_presigned_expires_at=None
            if multipart
            else now + timedelta(seconds=settings.s3_presigned_upload_ttl_seconds),
        )
        try:
            db.add(file)
            await db.flush()
            db.add(upload)
            await db.commit()
            return file, upload
        except IntegrityError as exc:
            constraint = getattr(exc.orig, "constraint_name", None) or getattr(
                getattr(exc.orig, "__cause__", None), "constraint_name", None
            )
            await db.rollback()
            if constraint not in collision_constraints:
                raise HTTPException(409, "File record constraint conflict") from None
        except BaseException:
            await db.rollback()
            raise
    raise HTTPException(503, "Unable to allocate a unique upload identity; retry")
