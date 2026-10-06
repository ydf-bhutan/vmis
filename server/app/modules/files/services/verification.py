from dataclasses import dataclass

from fastapi import HTTPException

from app.core.config import Settings
from app.integrations.object_storage.base import ObjectInfo, ObjectStorageBackend
from app.modules.files.constants import ScanStatus
from app.modules.files.models import File, FileUploadSession
from app.modules.files.policies import UploadPolicy
from app.modules.files.services.scanning import FileScanner
from app.modules.files.services.validation import detect_mime


@dataclass(frozen=True)
class VerificationResult:
    info: ObjectInfo
    detected_mime: str
    checksum: str | None
    scan_status: ScanStatus


async def verify_object(
    storage: ObjectStorageBackend,
    file: File,
    upload: FileUploadSession,
    key: str,
    policy: UploadPolicy,
    settings: Settings,
    scanner: FileScanner,
) -> VerificationResult:
    info = await storage.head_object(file.bucket, key)
    if info.size_bytes != upload.expected_size_bytes or not 0 < info.size_bytes <= min(
        policy.max_size_bytes, settings.file_max_upload_size_bytes
    ):
        raise HTTPException(
            422, "Uploaded size does not match the allowed declared size"
        )
    if info.metadata != {"file-id": str(file.id)}:
        raise HTTPException(422, "Uploaded object identity does not match this session")
    mime = info.content_type.split(";", 1)[0].strip().lower()
    if mime != upload.expected_mime_type:
        raise HTTPException(422, "Uploaded Content-Type does not match the session")
    initial = await storage.get_object_range(
        file.bucket, key, min(info.size_bytes, 8192), etag=info.etag
    )
    detected = detect_mime(initial)
    if detected != mime or detected not in policy.allowed_mime_types:
        raise HTTPException(422, "Declared and detected file types do not match")
    checksum = None
    if upload.expected_checksum_sha256:
        checksum = await storage.checksum_sha256(
            file.bucket,
            key,
            etag=info.etag,
            max_bytes=settings.file_checksum_max_size_bytes,
        )
        if checksum != upload.expected_checksum_sha256:
            raise HTTPException(422, "Uploaded SHA-256 checksum does not match")
    scan = await scanner.scan(file, storage, key)
    file.scan_status = scan
    if scan not in {ScanStatus.NOT_CONFIGURED, ScanStatus.CLEAN}:
        raise HTTPException(
            422 if scan == ScanStatus.INFECTED else 503,
            "File scanner did not approve this object",
        )
    return VerificationResult(info, detected, checksum, scan)
