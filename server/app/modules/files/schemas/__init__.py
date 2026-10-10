import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from app.modules.files.constants import (
    FileStatus,
    FileVisibility,
    ScanStatus,
    UploadType,
)

Sha256 = Annotated[str, StringConstraints(pattern=r"^[a-fA-F0-9]{64}$", to_lower=True)]


class UploadCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    filename: str = Field(min_length=1, max_length=500)
    content_type: str = Field(min_length=1, max_length=150)
    size_bytes: int = Field(gt=0, le=5 * 1024**3, strict=True)
    purpose: str = Field(min_length=1, max_length=100)
    checksum_sha256: Sha256 | None = None

    @field_validator("content_type")
    @classmethod
    def normalize_mime(cls, value: str) -> str:
        return value.lower()


class FileMetadata(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    original_filename: str
    mime_type: str
    detected_mime_type: str | None
    size_bytes: int | None
    checksum_sha256: str | None
    visibility: FileVisibility
    status: FileStatus
    scan_status: ScanStatus
    purpose: str
    is_temporary: bool
    expires_at: datetime | None
    verified_at: datetime | None
    created_at: datetime
    updated_at: datetime
    deleted_at: datetime | None
    purged_at: datetime | None


class UploadResponse(BaseModel):
    file_id: uuid.UUID
    upload_session_id: uuid.UUID
    upload_type: UploadType
    upload_method: str | None = None
    upload_url: str | None = None
    required_headers: dict[str, str] = Field(default_factory=dict)
    expires_at: datetime
    session_expires_at: datetime
    max_size_bytes: int
    part_size_bytes: int | None = None
    total_parts: int | None = None


class PartUrlResponse(BaseModel):
    upload_session_id: uuid.UUID
    part_number: int
    size_bytes: int
    upload_url: str
    upload_method: str = "PUT"
    required_headers: dict[str, str] = Field(default_factory=dict)
    expires_at: datetime


class CompletedPart(BaseModel):
    model_config = ConfigDict(extra="forbid")

    part_number: int = Field(ge=1, le=10000, strict=True)
    etag: str = Field(
        min_length=1, max_length=255, pattern=r'^(?:"[a-fA-F0-9-]+"|[a-fA-F0-9-]+)$'
    )


class MultipartComplete(BaseModel):
    model_config = ConfigDict(extra="forbid")

    parts: list[CompletedPart] = Field(min_length=1, max_length=10000)

    @field_validator("parts")
    @classmethod
    def ordered_parts(cls, parts: list[CompletedPart]) -> list[CompletedPart]:
        numbers = [p.part_number for p in parts]
        if numbers != sorted(set(numbers)):
            raise ValueError("Part numbers must be unique and in ascending order")
        return parts


class DownloadResponse(BaseModel):
    file_id: uuid.UUID
    download_url: str
    expires_at: datetime


class StorageHealth(BaseModel):
    status: str
    provider: str = "s3"
    malware_scanning: str = "NOT_CONFIGURED"
