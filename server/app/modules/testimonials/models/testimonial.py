import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.modules.users.models import User


class Testimonial(Base):
    __tablename__ = "testimonials"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    # Null for a story staff added on someone's behalf; author_* then name them.
    submitter_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), index=True
    )
    author_name: Mapped[str | None] = mapped_column(String(120))
    author_role: Mapped[str | None] = mapped_column(String(120))
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    consent_confirmed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )
    title: Mapped[str] = mapped_column(String(200))
    experience_description: Mapped[str] = mapped_column(Text)
    lessons_learned: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(
        String(20), default="PENDING", server_default="PENDING"
    )
    status_changed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    status_changed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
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

    submitter: Mapped["User | None"] = relationship(
        foreign_keys=[submitter_user_id], lazy="selectin"
    )
    created_by: Mapped["User | None"] = relationship(
        foreign_keys=[created_by_user_id], lazy="selectin"
    )
    status_changed_by: Mapped["User | None"] = relationship(
        foreign_keys=[status_changed_by_user_id], lazy="selectin"
    )
    status_events: Mapped[list["TestimonialStatusEvent"]] = relationship(
        cascade="all, delete-orphan",
        order_by="TestimonialStatusEvent.created_at",
        lazy="selectin",
    )

    __table_args__ = (
        CheckConstraint(
            "status IN ('PENDING','PUBLISHED','REJECTED','UNPUBLISHED','WITHDRAWN')",
            name="ck_testimonials_status",
        ),
        CheckConstraint(
            "length(btrim(title)) BETWEEN 1 AND 200",
            name="ck_testimonials_title",
        ),
        CheckConstraint(
            "length(btrim(experience_description)) BETWEEN 1 AND 10000",
            name="ck_testimonials_experience",
        ),
        CheckConstraint(
            "length(btrim(lessons_learned)) BETWEEN 1 AND 10000",
            name="ck_testimonials_lessons",
        ),
        CheckConstraint(
            "submitter_user_id IS NOT NULL OR ("
            "author_name IS NOT NULL AND author_role IS NOT NULL "
            "AND consent_confirmed_at IS NOT NULL)",
            name="ck_testimonials_author",
        ),
        CheckConstraint(
            "(author_name IS NULL OR length(btrim(author_name)) BETWEEN 1 AND 120) "
            "AND (author_role IS NULL OR length(btrim(author_role)) BETWEEN 1 AND 120)",
            name="ck_testimonials_author_text",
        ),
        CheckConstraint(
            "submitter_user_id IS NULL OR lessons_learned IS NOT NULL",
            name="ck_testimonials_submitter_lessons",
        ),
        Index("ix_testimonials_status_created_at", "status", "created_at"),
    )


class TestimonialStatusEvent(Base):
    __tablename__ = "testimonial_status_events"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    testimonial_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("testimonials.id", ondelete="CASCADE"), index=True
    )
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    from_status: Mapped[str | None] = mapped_column(String(20))
    to_status: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        # Actual insert time, so history stays ordered within one transaction.
        default=func.clock_timestamp(),
        server_default=func.now(),
    )

    actor: Mapped["User | None"] = relationship(lazy="selectin")

    __table_args__ = (
        CheckConstraint(
            "from_status IS NULL OR "
            "from_status IN ('PENDING','PUBLISHED','REJECTED','UNPUBLISHED','WITHDRAWN')",
            name="ck_testimonial_events_from_status",
        ),
        CheckConstraint(
            "to_status IN ('PENDING','PUBLISHED','REJECTED','UNPUBLISHED','WITHDRAWN')",
            name="ck_testimonial_events_to_status",
        ),
    )
