import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class PublicCoordinatorProfile(Base):
    __tablename__ = "public_coordinator_profiles"
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), primary_key=True
    )
    public_id: Mapped[uuid.UUID] = mapped_column(default=uuid.uuid4, unique=True)
    version: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    draft_revision_id: Mapped[uuid.UUID | None] = mapped_column()
    published_revision_id: Mapped[uuid.UUID | None] = mapped_column()
    is_published: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false"
    )
    __table_args__ = (
        ForeignKeyConstraint(
            ["user_id", "draft_revision_id"],
            ["public_coordinator_revisions.user_id", "public_coordinator_revisions.id"],
            use_alter=True,
            name="fk_public_coordinator_draft",
        ),
        ForeignKeyConstraint(
            ["user_id", "published_revision_id"],
            ["public_coordinator_revisions.user_id", "public_coordinator_revisions.id"],
            use_alter=True,
            name="fk_public_coordinator_published",
        ),
        CheckConstraint("version >= 0", name="ck_public_coordinator_version"),
        CheckConstraint(
            "NOT is_published OR published_revision_id IS NOT NULL",
            name="ck_public_coordinator_publication",
        ),
    )


class PublicCoordinatorRevision(Base):
    __tablename__ = "public_coordinator_revisions"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("public_coordinator_profiles.user_id", ondelete="RESTRICT"),
        index=True,
    )
    number: Mapped[int] = mapped_column(Integer)
    portrait_file_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("files.id", ondelete="RESTRICT")
    )
    introduction: Mapped[str] = mapped_column(Text)
    quote: Mapped[str | None] = mapped_column(String(600))
    status: Mapped[str] = mapped_column(String(30), default="DRAFT")
    feedback: Mapped[str | None] = mapped_column(String(2000))
    created_by_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    __table_args__ = (
        UniqueConstraint("user_id", "number", name="uq_public_coordinator_revision"),
        UniqueConstraint("user_id", "id", name="uq_public_coordinator_revision_owner"),
        CheckConstraint(
            "status IN ('DRAFT','PENDING','APPROVED','CHANGES_REQUESTED','REJECTED')",
            name="ck_public_coordinator_review",
        ),
        CheckConstraint(
            "length(introduction) <= 1200", name="ck_public_coordinator_intro"
        ),
    )


class PublicCoordinatorEvent(Base):
    __tablename__ = "public_coordinator_events"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("public_coordinator_profiles.user_id", ondelete="RESTRICT"),
        index=True,
    )
    revision_id: Mapped[uuid.UUID | None] = mapped_column()
    actor_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    version: Mapped[int] = mapped_column(Integer)
    action: Mapped[str] = mapped_column(String(30))
    feedback: Mapped[str | None] = mapped_column(String(2000))
    snapshot: Mapped[dict[str, Any]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    __table_args__ = (
        ForeignKeyConstraint(
            ["user_id", "revision_id"],
            ["public_coordinator_revisions.user_id", "public_coordinator_revisions.id"],
            name="fk_public_coordinator_event_revision_owner",
            ondelete="RESTRICT",
        ),
        UniqueConstraint(
            "user_id", "version", name="uq_public_coordinator_event_version"
        ),
    )
