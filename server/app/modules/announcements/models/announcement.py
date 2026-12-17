import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

# Readers only ever see announcements with visible description text. Drafts may
# be saved before the description is written.
DESCRIPTION_REQUIRED = (
    "status = 'DRAFT' OR "
    "regexp_replace(content, '<[^>]*>|&nbsp;|&#160;|\\s|\\u00a0', '', 'g') <> ''"
)


class Announcement(Base):
    __tablename__ = "announcements"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    title: Mapped[str] = mapped_column(String(200), default="", server_default="")
    content: Mapped[str] = mapped_column(Text, default="", server_default="")
    status: Mapped[str] = mapped_column(
        String(20), default="DRAFT", server_default="DRAFT"
    )
    publish_method: Mapped[str | None] = mapped_column(String(20))
    target_all: Mapped[bool] = mapped_column(default=True, server_default=text("true"))
    scheduled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    edited_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Pinned announcements lead readers' lists until unpinned or pinned_until.
    is_pinned: Mapped[bool] = mapped_column(default=False, server_default=text("false"))
    pinned_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deleted_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    updated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    roles: Mapped[list["AnnouncementRole"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin"
    )
    locations: Mapped[list["AnnouncementLocation"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin"
    )
    organizations: Mapped[list["AnnouncementOrganization"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin"
    )
    attachments: Mapped[list["AnnouncementAttachment"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin"
    )

    __table_args__ = (
        CheckConstraint(
            "edited_at IS NULL OR published_at IS NOT NULL",
            name="ck_announcements_edited_published",
        ),
        Index(
            "ix_announcements_live_schedule",
            "scheduled_at",
            "id",
            postgresql_where=text("deleted_at IS NULL AND status = 'SCHEDULED'"),
        ),
        CheckConstraint(
            "status IN ('DRAFT','SCHEDULED','PUBLISHED','ARCHIVED')",
            name="ck_announcements_status",
        ),
        CheckConstraint(
            "publish_method IS NULL OR publish_method IN ('NOW','SCHEDULED')",
            name="ck_announcements_publish_method",
        ),
        CheckConstraint("length(title) <= 200", name="ck_announcements_title"),
        CheckConstraint(DESCRIPTION_REQUIRED, name="ck_announcements_description"),
        CheckConstraint(
            "(status <> 'SCHEDULED' OR scheduled_at IS NOT NULL) AND "
            "(status <> 'PUBLISHED' OR published_at IS NOT NULL) AND "
            "(status <> 'ARCHIVED' OR archived_at IS NOT NULL)",
            name="ck_announcements_status_dates",
        ),
        Index("ix_announcements_status_publish", "status", "published_at"),
        Index("ix_announcements_status_schedule", "status", "scheduled_at"),
        Index("ix_announcements_created", "created_at"),
        CheckConstraint(
            "pinned_until IS NULL OR is_pinned", name="ck_announcements_pin_until"
        ),
        Index(
            "ix_announcements_live_pins",
            "published_at",
            "id",
            postgresql_where=text("is_pinned AND deleted_at IS NULL"),
        ),
    )


class AnnouncementRole(Base):
    __tablename__ = "announcement_roles"
    announcement_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("announcements.id", ondelete="CASCADE"), primary_key=True
    )
    role_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("roles.id", ondelete="RESTRICT"), primary_key=True
    )


class AnnouncementLocation(Base):
    __tablename__ = "announcement_locations"
    announcement_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("announcements.id", ondelete="CASCADE"), primary_key=True
    )
    location_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("locations.id", ondelete="RESTRICT"), primary_key=True
    )


class AnnouncementOrganization(Base):
    __tablename__ = "announcement_organizations"
    announcement_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("announcements.id", ondelete="CASCADE"), primary_key=True
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="RESTRICT"), primary_key=True
    )


class AnnouncementAttachment(Base):
    __tablename__ = "announcement_attachments"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    announcement_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("announcements.id", ondelete="CASCADE"), index=True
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
        CheckConstraint("file_size > 0", name="ck_announcement_attachments_size"),
        UniqueConstraint(
            "announcement_id", "file_id", name="uq_announcement_attachment"
        ),
    )


class AnnouncementReceipt(Base):
    """When a reader first opened an announcement."""

    __tablename__ = "announcement_receipts"
    announcement_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("announcements.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    read_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    __table_args__ = (
        Index("ix_announcement_receipts_user", "user_id"),
        Index(
            "ix_announcement_receipts_announcement_read", "announcement_id", "read_at"
        ),
    )
