import uuid
from datetime import datetime
from typing import ClassVar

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
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.modules.files.constants import UploadStatus, UploadType


class FileUploadSession(Base):
    __tablename__ = "file_upload_sessions"
    __mapper_args__: ClassVar[dict] = {"eager_defaults": True}  # type: ignore[misc]

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    file_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("files.id", ondelete="RESTRICT"), unique=True
    )
    upload_type: Mapped[UploadType] = mapped_column(
        Enum(
            UploadType,
            native_enum=False,
            create_constraint=True,
            name="file_upload_type",
        )
    )
    status: Mapped[UploadStatus] = mapped_column(
        Enum(
            UploadStatus,
            native_enum=False,
            create_constraint=True,
            name="file_upload_status",
        ),
        default=UploadStatus.INITIATED,
        server_default="INITIATED",
    )
    upload_object_key: Mapped[str] = mapped_column(String(1024), unique=True)
    multipart_upload_id: Mapped[str | None] = mapped_column(String(1024))
    expected_size_bytes: Mapped[int] = mapped_column(BigInteger)
    expected_mime_type: Mapped[str] = mapped_column(String(150))
    expected_checksum_sha256: Mapped[str | None] = mapped_column(String(64))
    part_size_bytes: Mapped[int | None] = mapped_column(BigInteger)
    expected_parts: Mapped[int | None] = mapped_column()
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_presigned_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    aborted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    staging_cleaned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        CheckConstraint("expected_size_bytes > 0", name="ck_upload_sessions_size"),
        CheckConstraint("expires_at > created_at", name="ck_upload_sessions_expiry"),
        CheckConstraint(
            "expected_checksum_sha256 IS NULL OR expected_checksum_sha256 ~ '^[a-f0-9]{64}$'",
            name="ck_upload_sessions_checksum",
        ),
        CheckConstraint(
            "upload_type <> 'MULTIPART' OR (part_size_bytes IS NOT NULL AND expected_parts IS NOT NULL AND part_size_bytes >= 5242880 AND expected_parts BETWEEN 1 AND 10000)",
            name="ck_upload_sessions_multipart_parts",
        ),
        UniqueConstraint("multipart_upload_id", name="uq_upload_sessions_provider_id"),
        CheckConstraint(
            "status <> 'COMPLETED' OR completed_at IS NOT NULL",
            name="ck_upload_sessions_completed_timestamp",
        ),
        CheckConstraint(
            "status <> 'ABORTED' OR aborted_at IS NOT NULL",
            name="ck_upload_sessions_aborted_timestamp",
        ),
        Index("ix_upload_sessions_owner_created", "created_by_user_id", "created_at"),
        Index(
            "ix_upload_sessions_active_expiry",
            "expires_at",
            postgresql_where=text("status IN ('INITIATED','UPLOADING')"),
        ),
        Index(
            "ix_upload_sessions_staging_cleanup",
            "last_presigned_expires_at",
            postgresql_where=text("staging_cleaned_at IS NULL"),
        ),
    )
