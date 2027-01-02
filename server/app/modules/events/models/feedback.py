import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.modules.events.models.event import Event
from app.shared.workflow_models import IdentityTimestamps

if TYPE_CHECKING:
    from app.modules.users.models.user import User


class EventFeedback(IdentityTimestamps, Base):
    __tablename__ = "event_feedback"

    event_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE")
    )
    volunteer_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), index=True
    )
    content: Mapped[str | None] = mapped_column(String(30000))
    overall_rating: Mapped[int | None] = mapped_column(Integer)
    organization_rating: Mapped[int | None] = mapped_column(Integer)
    relevance_rating: Mapped[int | None] = mapped_column(Integer)
    safety_rating: Mapped[int | None] = mapped_column(Integer)
    custom_answers: Mapped[dict] = mapped_column(
        JSONB, default=dict, server_default=text("'{}'::jsonb"), nullable=False
    )
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    event: Mapped[Event] = relationship()
    volunteer: Mapped["User"] = relationship()

    __table_args__ = (
        CheckConstraint(
            "content IS NULL OR length(btrim(content)) BETWEEN 1 AND 30000",
            name="ck_event_feedback_content",
        ),
        CheckConstraint(
            "overall_rating IS NULL OR overall_rating BETWEEN 1 AND 5",
            name="ck_event_feedback_overall_rating",
        ),
        CheckConstraint(
            "organization_rating IS NULL OR organization_rating BETWEEN 1 AND 5",
            name="ck_event_feedback_organization_rating",
        ),
        CheckConstraint(
            "relevance_rating IS NULL OR relevance_rating BETWEEN 1 AND 5",
            name="ck_event_feedback_relevance_rating",
        ),
        CheckConstraint(
            "safety_rating IS NULL OR safety_rating BETWEEN 1 AND 5",
            name="ck_event_feedback_safety_rating",
        ),
        UniqueConstraint(
            "event_id", "volunteer_user_id", name="uq_event_feedback_event_volunteer"
        ),
        Index("ix_event_feedback_event_submitted", "event_id", "submitted_at"),
        ForeignKeyConstraint(
            ["event_id", "volunteer_user_id"],
            ["event_registrations.event_id", "event_registrations.volunteer_user_id"],
            ondelete="CASCADE",
            name="fk_event_feedback_registration",
        ),
    )
