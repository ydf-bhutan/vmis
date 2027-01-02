import io
import re
import unicodedata
import uuid
import zipfile
from datetime import UTC, datetime
from pathlib import PurePosixPath
from urllib.parse import quote

import filetype
from defusedxml import ElementTree as SafeElementTree
from defusedxml.common import DefusedXmlException
from fastapi import HTTPException

from app.core.config import Settings
from app.modules.files.policies.uploads import UploadPolicy
from app.modules.files.schemas.file import UploadCreate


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


MARKDOWN = "text/markdown"
OFFICE_PACKAGE_TYPES = {
    "word/document.xml": (
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml",
    ),
    "xl/workbook.xml": (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml",
    ),
    "ppt/presentation.xml": (
        "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        "application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml",
    ),
}


def is_plain_text(content: bytes) -> bool:
    """Readable UTF-8 with no control characters, and not another known file type."""
    if filetype.guess(content) is not None or content.lstrip().startswith(b"%PDF-"):
        return False
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        return False
    return bool(text.strip()) and not any(
        unicodedata.category(character) == "Cc" and character not in "\t\n\r\f"
        for character in text
    )


def detect_resource_document_mime(content: bytes, declared_mime: str) -> str:
    """Verify supported OOXML packages without extracting or decompressing parts."""
    if declared_mime == MARKDOWN:
        if not is_plain_text(content):
            raise HTTPException(422, "This is not a readable UTF-8 text file")
        return MARKDOWN
    if declared_mime not in {mime for mime, _ in OFFICE_PACKAGE_TYPES.values()}:
        return detect_mime(content)
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            members = archive.infolist()
            if len(members) > 10_000:
                raise HTTPException(422, "Uploaded document package is invalid")
            parts = {member.filename: member for member in members}
            content_types = parts.get("[Content_Types].xml")
            if content_types is None or content_types.file_size > 64 * 1024:
                raise HTTPException(422, "Uploaded document package is invalid")
            content_type_root = SafeElementTree.fromstring(archive.read(content_types))
            overrides = {
                (item.attrib.get("PartName"), item.attrib.get("ContentType"))
                for item in content_type_root
            }
            detected = next(
                (
                    mime
                    for part, (mime, main_type) in OFFICE_PACKAGE_TYPES.items()
                    if part in parts and (f"/{part}", main_type) in overrides
                ),
                None,
            )
    except (
        zipfile.BadZipFile,
        OSError,
        ValueError,
        DefusedXmlException,
        SafeElementTree.ParseError,
    ) as exc:
        raise HTTPException(422, "Uploaded document package is invalid") from exc
    if detected is None:
        raise HTTPException(422, "Uploaded document format is not supported")
    return detected


def content_disposition(filename: str, *, inline: bool = False) -> str:
    # ASCII fallback plus RFC 5987 encoding; no controls or quoted-header injection.
    safe = safe_filename(filename)
    ascii_name = re.sub(r"[^A-Za-z0-9._ -]", "_", safe)[:150] or "download"
    disposition = "inline" if inline else "attachment"
    return f"{disposition}; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(safe, safe='')}"


def utcnow() -> datetime:
    return datetime.now(UTC)
