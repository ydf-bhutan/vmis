import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Numeric,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.shared.workflow_models import IdentityTimestamps


class ServiceHourRecord(IdentityTimestamps, Base):
    __tablename__ = "service_hour_records"

    registration_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("event_registrations.id", ondelete="RESTRICT")
    )
    event_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("events.id", ondelete="RESTRICT")
    )
    volunteer_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    hours: Mapped[Decimal] = mapped_column(Numeric(8, 2))
    source: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20))
    submitted_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    reviewed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    review_note: Mapped[str | None] = mapped_column(String(2000))

    __table_args__ = (
        ForeignKeyConstraint(
            ["registration_id", "event_id", "volunteer_user_id"],
            [
                "event_registrations.id",
                "event_registrations.event_id",
                "event_registrations.volunteer_user_id",
            ],
            name="fk_service_hour_registration_identity",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("registration_id", name="uq_service_hour_registration"),
        CheckConstraint("hours > 0", name="ck_service_hour_positive"),
        CheckConstraint(
            "source IN ('EVENT_CREDIT','CHECK_IN_OUT','MANUAL')",
            name="ck_service_hour_source",
        ),
        CheckConstraint(
            "status IN ('PENDING','VERIFIED','REJECTED')",
            name="ck_service_hour_status",
        ),
        CheckConstraint(
            "(status = 'PENDING' AND reviewed_at IS NULL AND reviewed_by_user_id IS NULL) OR (status <> 'PENDING' AND reviewed_at IS NOT NULL)",
            name="ck_service_hour_review_state",
        ),
        Index("ix_service_hour_volunteer_status", "volunteer_user_id", "status"),
        Index("ix_service_hour_event_status", "event_id", "status"),
    )


class ServiceHourAction(Base):
    __tablename__ = "service_hour_actions"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    service_hour_record_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("service_hour_records.id", ondelete="RESTRICT")
    )
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    action: Mapped[str] = mapped_column(String(30))
    hours: Mapped[Decimal] = mapped_column(Numeric(8, 2))
    note: Mapped[str | None] = mapped_column(String(2000))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    __table_args__ = (
        CheckConstraint(
            "action IN ('SUBMITTED','MANUAL_SUBMITTED','VERIFIED','REJECTED')",
            name="ck_service_hour_action",
        ),
        Index("ix_service_hour_action_record", "service_hour_record_id", "created_at"),
    )


class VolunteerAward(IdentityTimestamps, Base):
    __tablename__ = "volunteer_awards"

    volunteer_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    recognition_rule_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("recognition_rules.id", ondelete="RESTRICT")
    )
    verified_hours_at_award: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    threshold_at_award: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    awarded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    celebration_seen_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )

    __table_args__ = (
        UniqueConstraint(
            "volunteer_user_id",
            "recognition_rule_id",
            name="uq_volunteer_award_rule",
        ),
        Index("ix_volunteer_award_user", "volunteer_user_id", "awarded_at"),
    )
