import uuid
from datetime import date, datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, query_expression, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.modules.resource_categories.models import ResourceCategory


class Resource(Base):
    __tablename__ = "resources"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(200))
    youtube_video_id: Mapped[str | None] = mapped_column(String(11))
    learning_platform_url: Mapped[str | None] = mapped_column(String(2048))
    resource_category_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("resource_categories.id", ondelete="RESTRICT"), index=True
    )
    resource_date: Mapped[date] = mapped_column(Date)
    description: Mapped[str] = mapped_column(Text, default="", server_default="")
    status: Mapped[str] = mapped_column(
        String(20), default="DRAFT", server_default="DRAFT"
    )
    archived_from_status: Mapped[str | None] = mapped_column(String(20))
    access_all: Mapped[bool] = mapped_column(default=True, server_default=text("true"))
    is_public: Mapped[bool] = mapped_column(default=False, server_default=text("false"))
    public_attachment_count: Mapped[int | None] = query_expression()
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    updated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deleted_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    roles: Mapped[list["ResourceRole"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin"
    )
    category: Mapped["ResourceCategory"] = relationship(lazy="raise")
    attachments: Mapped[list["ResourceAttachment"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin"
    )

    __table_args__ = (
        CheckConstraint(
            "learning_platform_url IS NULL OR youtube_video_id IS NULL",
            name="ck_resources_platform_video",
        ),
        CheckConstraint(
            "NOT is_public OR access_all", name="ck_resources_public_access"
        ),
        Index(
            "ix_resources_public_created",
            "created_at",
            "id",
            postgresql_where=text("is_public AND status = 'ACTIVE'"),
        ),
        CheckConstraint(
            "status IN ('DRAFT','ACTIVE','ARCHIVED')",
            name="ck_resources_status",
        ),
        CheckConstraint(
            "youtube_video_id IS NULL OR youtube_video_id ~ '^[A-Za-z0-9_-]{11}$'",
            name="ck_resources_youtube_video_id",
        ),
        CheckConstraint(
            "archived_from_status IS NULL OR archived_from_status IN ('DRAFT','ACTIVE')",
            name="ck_resources_archived_from_status",
        ),
        CheckConstraint(
            "(status = 'ARCHIVED' AND archived_at IS NOT NULL AND archived_from_status IS NOT NULL) OR "
            "(status <> 'ARCHIVED' AND archived_at IS NULL AND archived_from_status IS NULL)",
            name="ck_resources_archive_state",
        ),
        Index("ix_resources_status_date", "status", "resource_date"),
        Index("ix_resources_created_at", "created_at"),
    )


class ResourceRole(Base):
    __tablename__ = "resource_roles"

    resource_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("resources.id", ondelete="CASCADE"), primary_key=True
    )
    role_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("roles.id", ondelete="RESTRICT"), primary_key=True
    )


class ResourceAttachment(Base):
    __tablename__ = "resource_attachments"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    resource_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("resources.id", ondelete="CASCADE"), index=True
    )
    file_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("files.id", ondelete="RESTRICT"), unique=True
    )
    file_name: Mapped[str] = mapped_column(String(500))
    file_size: Mapped[int] = mapped_column(BigInteger)
    mime_type: Mapped[str] = mapped_column(String(150))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    __table_args__ = (
        CheckConstraint("file_size > 0", name="ck_resource_attachments_size"),
        UniqueConstraint("resource_id", "file_id", name="uq_resource_attachment"),
    )
