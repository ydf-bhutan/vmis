import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.modules.events.models.event import Event
from app.modules.events.models.registration import EventRegistration
from app.shared.workflow_models import IdentityTimestamps

if TYPE_CHECKING:
    from app.modules.files.models.file import File
    from app.modules.users.models.user import User


class EventSession(IdentityTimestamps, Base):
    __tablename__ = "event_sessions"

    event_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE")
    )
    session_order: Mapped[int] = mapped_column(Integer)
    session_date: Mapped[date] = mapped_column(Date())
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    service_hours: Mapped[Decimal] = mapped_column(Numeric(6, 2))

    event: Mapped[Event] = relationship(back_populates="sessions")
    attendance: Mapped[list["EventSessionAttendance"]] = relationship(
        back_populates="session",
        overlaps="registration,session_attendance",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    files: Mapped[list["EventSessionFile"]] = relationship(
        back_populates="session", cascade="all, delete-orphan", passive_deletes=True
    )

    __table_args__ = (
        UniqueConstraint("event_id", "session_date", name="uq_event_session_date"),
        UniqueConstraint("id", "event_id", name="uq_event_session_identity"),
        CheckConstraint("session_order >= 0", name="ck_event_session_order"),
        CheckConstraint("end_at > start_at", name="ck_event_session_time_order"),
        CheckConstraint("service_hours > 0", name="ck_event_session_hours_positive"),
    )


class EventSessionFile(Base):
    __tablename__ = "event_session_files"

    event_session_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("event_sessions.id", ondelete="CASCADE"), primary_key=True
    )
    file_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("files.id", ondelete="RESTRICT"), primary_key=True, index=True
    )
    uploaded_by_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    session: Mapped[EventSession] = relationship(back_populates="files")
    file: Mapped["File"] = relationship()


class EventSessionAttendance(IdentityTimestamps, Base):
    __tablename__ = "event_session_attendance"

    event_session_id: Mapped[uuid.UUID]
    event_id: Mapped[uuid.UUID]
    registration_id: Mapped[uuid.UUID] = mapped_column(index=True)
    attendance_status: Mapped[str] = mapped_column(
        String(20), default="NOT_MARKED", server_default="NOT_MARKED"
    )
    attendance_review_required: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false"), nullable=False
    )
    check_in_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    check_out_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    review_note: Mapped[str | None] = mapped_column(String(2000))

    session: Mapped[EventSession] = relationship(
        back_populates="attendance", overlaps="registration,session_attendance"
    )
    registration: Mapped[EventRegistration] = relationship(
        back_populates="session_attendance", overlaps="session,attendance"
    )
    updated_by: Mapped["User | None"] = relationship()

    __table_args__ = (
        ForeignKeyConstraint(
            ["event_session_id", "event_id"],
            ["event_sessions.id", "event_sessions.event_id"],
            name="fk_session_attendance_session_event",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["registration_id", "event_id"],
            ["event_registrations.id", "event_registrations.event_id"],
            name="fk_session_attendance_registration_event",
            ondelete="RESTRICT",
        ),
        UniqueConstraint(
            "event_session_id",
            "registration_id",
            name="uq_session_attendance_registration",
        ),
        CheckConstraint(
            "attendance_status IN ('NOT_MARKED','PRESENT','ABSENT')",
            name="ck_session_attendance_status",
        ),
        CheckConstraint(
            "check_out_at IS NULL OR check_in_at IS NOT NULL",
            name="ck_session_checkout_requires_checkin",
        ),
        CheckConstraint(
            "check_out_at IS NULL OR check_out_at >= check_in_at",
            name="ck_session_attendance_time_order",
        ),
        CheckConstraint(
            "review_note IS NULL OR length(btrim(review_note)) BETWEEN 3 AND 2000",
            name="ck_session_attendance_review_note",
        ),
    )
