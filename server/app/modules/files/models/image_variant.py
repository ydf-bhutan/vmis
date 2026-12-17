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
    Integer,
    String,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.modules.files.constants import ImageVariantStatus


class FileImageVariant(Base):
    """Durable job and result for one file's optimized display image.

    PostgreSQL owns the job state; Celery messages only carry the file ID and
    the current lease token, so lost or duplicated messages are harmless.
    """

    __tablename__ = "file_image_variants"
    __mapper_args__: ClassVar[dict] = {"eager_defaults": True}  # type: ignore[misc]

    file_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("files.id", ondelete="CASCADE"), primary_key=True
    )
    status: Mapped[ImageVariantStatus] = mapped_column(
        Enum(
            ImageVariantStatus,
            native_enum=False,
            create_constraint=True,
            name="file_image_variant_status",
        ),
        default=ImageVariantStatus.PENDING,
        server_default="PENDING",
    )
    attempts: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    available_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    lease_token: Mapped[uuid.UUID | None]
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error_code: Mapped[str | None] = mapped_column(String(64))
    object_key: Mapped[str | None] = mapped_column(String(1100))
    mime_type: Mapped[str | None] = mapped_column(String(150))
    width: Mapped[int | None] = mapped_column(Integer)
    height: Mapped[int | None] = mapped_column(Integer)
    size_bytes: Mapped[int | None] = mapped_column(BigInteger)
    etag: Mapped[str | None] = mapped_column(String(255))
    version_id: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        CheckConstraint("attempts >= 0", name="ck_file_image_variants_attempts"),
        CheckConstraint(
            "status <> 'READY' OR (object_key IS NOT NULL AND etag IS NOT NULL "
            "AND mime_type IS NOT NULL AND size_bytes > 0 AND width > 0 "
            "AND height > 0 AND completed_at IS NOT NULL)",
            name="ck_file_image_variants_ready",
        ),
        Index(
            "ix_file_image_variants_due",
            "available_at",
            postgresql_where=text("status IN ('PENDING','PROCESSING')"),
        ),
    )
