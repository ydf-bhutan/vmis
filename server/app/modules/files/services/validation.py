import re
import unicodedata
import uuid
from datetime import UTC, datetime
from pathlib import PurePosixPath
from urllib.parse import quote

import filetype
from fastapi import HTTPException

from app.core.config import Settings
from app.modules.files.policies import UploadPolicy
from app.modules.files.schemas import UploadCreate


def safe_filename(filename: str) -> str:
    value = unicodedata.normalize("NFKC", filename).strip()
    if any(unicodedata.category(c).startswith("C") for c in value):
        raise HTTPException(422, "Filename contains control characters")
    value = value.replace("\\", "/").rsplit("/", 1)[-1]
    value = re.sub(r'[<>:"|?*]', "_", value).strip(". ")
    if not value or len(value) > 500 or len(value.encode("utf-8")) > 1000:
        raise HTTPException(422, "Invalid filename")
    return value


def validate_request(
    data: UploadCreate, policy: UploadPolicy, settings: Settings
) -> tuple[str, str]:
    name = safe_filename(data.filename)
    extension = PurePosixPath(name.lower()).suffix.lstrip(".")
    if data.content_type not in policy.allowed_mime_types:
        raise HTTPException(422, "Unsupported content type for this purpose")
    if extension not in policy.extensions[data.content_type]:
        raise HTTPException(422, "Filename extension does not match the declared type")
    if data.size_bytes > min(
        policy.max_size_bytes, settings.file_max_upload_size_bytes
    ):
        raise HTTPException(413, "File exceeds the allowed upload size")
    if data.checksum_sha256 and data.size_bytes > settings.file_checksum_max_size_bytes:
        raise HTTPException(
            422, "File exceeds the configured synchronous checksum verification limit"
        )
    return name, extension


def object_keys(
    environment: str,
    purpose: str,
    file_id: uuid.UUID,
    session_id: uuid.UUID,
    now: datetime,
) -> tuple[str, str]:
    # Purpose names originate in the internal registry, never arbitrary paths.
    prefix = re.sub(r"[^a-z0-9-]", "-", purpose.lower()).strip("-")
    return (
        f"{environment}/files/{prefix}/{now:%Y/%m}/{file_id}",
        f"{environment}/staging/{session_id}/{file_id}",
    )


def detect_mime(content: bytes) -> str:
    found = filetype.guess(content)
    if found is None:
        raise HTTPException(422, "Uploaded content type could not be verified")
    return str(found.mime)


def content_disposition(filename: str, *, inline: bool = False) -> str:
    # ASCII fallback plus RFC 5987 encoding; no controls or quoted-header injection.
    safe = safe_filename(filename)
    ascii_name = re.sub(r"[^A-Za-z0-9._ -]", "_", safe)[:150] or "download"
    disposition = "inline" if inline else "attachment"
    return f"{disposition}; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(safe, safe='')}"


def utcnow() -> datetime:
    return datetime.now(UTC)
