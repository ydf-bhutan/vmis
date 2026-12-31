import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.modules.events.models.event import Event
from app.shared.workflow_models import IdentityTimestamps

if TYPE_CHECKING:
    from app.modules.events.models.session import EventSessionAttendance
    from app.modules.users.models.user import User


class EventRegistration(IdentityTimestamps, Base):
    __tablename__ = "event_registrations"

    event_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE")
    )

    volunteer_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), index=True
    )
    status: Mapped[str] = mapped_column(
        String(20), default="REGISTERED", server_default="REGISTERED"
    )
    attendance_status: Mapped[str] = mapped_column(
        String(20), default="NOT_MARKED", server_default="NOT_MARKED"
    )
    # Why the place was allowed: an approved volunteer, or staff taking part.
    participation_basis: Mapped[str] = mapped_column(
        String(20), default="VOLUNTEER", server_default="VOLUNTEER"
    )
    attendance_review_required: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false"), nullable=False
    )
    attendance_review_resolved: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false"), nullable=False
    )
    registered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    waitlisted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancellation_reason: Mapped[str | None] = mapped_column(String(2000))
    check_in_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    check_out_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    attendance_updated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )

    event: Mapped["Event"] = relationship(back_populates="registrations")
    volunteer: Mapped["User"] = relationship(foreign_keys=[volunteer_user_id])
    attendance_updated_by: Mapped["User | None"] = relationship(
        foreign_keys=[attendance_updated_by_user_id]
    )
    session_attendance: Mapped[list["EventSessionAttendance"]] = relationship(
        back_populates="registration",
        overlaps="session,attendance",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    __table_args__ = (
        CheckConstraint(
            "cancellation_reason IS NULL OR length(btrim(cancellation_reason)) BETWEEN 3 AND 2000",
            name="ck_event_registrations_cancellation_reason_length",
        ),
        CheckConstraint(
            "status IN ('REGISTERED','WAITLISTED','CANCELLED')",
            name="ck_event_registrations_status",
        ),
        CheckConstraint(
            "attendance_status IN ('NOT_MARKED','PRESENT','ABSENT')",
            name="ck_event_registrations_attendance_status",
        ),
        CheckConstraint(
            "participation_basis IN ('VOLUNTEER','STAFF')",
            name="ck_event_registrations_participation_basis",
        ),
        CheckConstraint(
            "check_out_at IS NULL OR check_in_at IS NOT NULL",
            name="ck_event_registrations_checkout_requires_checkin",
        ),
        UniqueConstraint(
            "event_id",
            "volunteer_user_id",
            name="uq_event_registrations_event_volunteer",
        ),
        UniqueConstraint(
            "id", "event_id", "volunteer_user_id", name="uq_event_registration_identity"
        ),
        UniqueConstraint("id", "event_id", name="uq_event_registration_event"),
        Index("ix_event_registrations_event_status", "event_id", "status"),
        Index(
            "ix_event_registrations_waitlist",
            "event_id",
            "waitlisted_at",
            "id",
            postgresql_where=text("status = 'WAITLISTED'"),
        ),
        CheckConstraint(
            "check_out_at IS NULL OR check_out_at >= check_in_at",
            name="ck_event_registrations_attendance_time_order",
        ),
        Index(
            "ix_event_registrations_pending_review",
            "event_id",
            postgresql_where=text("attendance_review_required = true"),
        ),
    )


class EventSaved(IdentityTimestamps, Base):
    __tablename__ = "event_saved_events"

    event_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE")
    )
    volunteer_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    event: Mapped[Event] = relationship()
    volunteer: Mapped["User"] = relationship()

    __table_args__ = (
        UniqueConstraint(
            "event_id", "volunteer_user_id", name="uq_event_saved_event_volunteer"
        ),
        Index("ix_event_saved_volunteer_created", "volunteer_user_id", "created_at"),
    )
