import uuid
from datetime import datetime
from typing import Any, ClassVar

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.modules.files.constants import FileStatus, FileVisibility, ScanStatus


class File(Base):
    __tablename__ = "files"
    __mapper_args__: ClassVar[dict] = {"eager_defaults": True}  # type: ignore[misc]

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    storage_provider: Mapped[str] = mapped_column(
        String(50), default="s3", server_default="s3"
    )
    bucket: Mapped[str] = mapped_column(String(255))
    object_key: Mapped[str] = mapped_column(String(1024))
    original_filename: Mapped[str] = mapped_column(String(500))
    mime_type: Mapped[str] = mapped_column(String(150))
    detected_mime_type: Mapped[str | None] = mapped_column(String(150))
    extension: Mapped[str | None] = mapped_column(String(30))
    size_bytes: Mapped[int | None] = mapped_column(BigInteger)
    checksum_sha256: Mapped[str | None] = mapped_column(String(64))
    etag: Mapped[str | None] = mapped_column(String(255))
    version_id: Mapped[str | None] = mapped_column(String(255))
    visibility: Mapped[FileVisibility] = mapped_column(
        Enum(
            FileVisibility,
            native_enum=False,
            create_constraint=True,
            name="file_visibility",
        ),
        default=FileVisibility.PRIVATE,
        server_default="PRIVATE",
    )
    status: Mapped[FileStatus] = mapped_column(
        Enum(FileStatus, native_enum=False, create_constraint=True, name="file_status"),
        default=FileStatus.PENDING_UPLOAD,
        server_default="PENDING_UPLOAD",
    )
    scan_status: Mapped[ScanStatus] = mapped_column(
        Enum(
            ScanStatus,
            native_enum=False,
            create_constraint=True,
            name="file_scan_status",
        ),
        default=ScanStatus.NOT_CONFIGURED,
        server_default="NOT_CONFIGURED",
    )
    purpose: Mapped[str] = mapped_column(String(100))
    uploaded_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    is_temporary: Mapped[bool] = mapped_column(
        default=True, server_default=text("true")
    )
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    purged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    attributes: Mapped[dict[str, Any] | None] = mapped_column("metadata", JSONB)

    __table_args__ = (
        UniqueConstraint("bucket", "object_key", name="uq_files_bucket_key"),
        CheckConstraint("size_bytes IS NULL OR size_bytes >= 0", name="ck_files_size"),
        CheckConstraint(
            "checksum_sha256 IS NULL OR checksum_sha256 ~ '^[a-f0-9]{64}$'",
            name="ck_files_checksum",
        ),
        CheckConstraint(
            "NOT is_temporary OR expires_at IS NOT NULL",
            name="ck_files_temporary_expiry",
        ),
        CheckConstraint(
            "status <> 'READY' OR (verified_at IS NOT NULL AND size_bytes IS NOT NULL AND size_bytes > 0 AND detected_mime_type IS NOT NULL AND scan_status IN ('NOT_CONFIGURED','CLEAN'))",
            name="ck_files_ready_verified",
        ),
        CheckConstraint(
            "status <> 'DELETED' OR deleted_at IS NOT NULL",
            name="ck_files_deleted_timestamp",
        ),
        CheckConstraint(
            "purged_at IS NULL OR (status = 'DELETED' AND deleted_at IS NOT NULL)",
            name="ck_files_purged_deleted",
        ),
        Index("ix_files_owner_created", "uploaded_by_user_id", "created_at"),
        Index(
            "ix_files_temporary_expiry",
            "expires_at",
            postgresql_where=text("is_temporary AND purged_at IS NULL"),
        ),
        Index(
            "ix_files_purge_pending",
            "deleted_at",
            postgresql_where=text("status = 'DELETED' AND purged_at IS NULL"),
        ),
        Index("ix_files_status", "status"),
    )
