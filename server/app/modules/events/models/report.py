import uuid
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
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
    from app.modules.files.models.file import File


class EventReport(IdentityTimestamps, Base):
    __tablename__ = "event_reports"

    event_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE")
    )
    submitted_by_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    event_summary: Mapped[str] = mapped_column(Text)
    results_challenges: Mapped[str] = mapped_column(Text)
    activity_partners: Mapped[str] = mapped_column(Text, default="", server_default="")
    activity_key_outcomes: Mapped[str] = mapped_column(
        Text, default="", server_default=""
    )
    initiative_name: Mapped[str] = mapped_column(Text, default="", server_default="")
    initiative_objective: Mapped[str] = mapped_column(
        Text, default="", server_default=""
    )
    initiative_outcome: Mapped[str] = mapped_column(Text, default="", server_default="")
    initiative_value_addition: Mapped[str] = mapped_column(
        Text, default="", server_default=""
    )
    initiative_status: Mapped[str] = mapped_column(
        String(20), default="", server_default=""
    )
    initiative_ydf_alignment: Mapped[str] = mapped_column(
        Text, default="", server_default=""
    )
    challenges_risks: Mapped[str] = mapped_column(Text, default="", server_default="")
    opportunities: Mapped[str] = mapped_column(Text, default="", server_default="")
    upcoming_plans: Mapped[str] = mapped_column(Text, default="", server_default="")
    testimonials: Mapped[str] = mapped_column(Text, default="", server_default="")
    media_links: Mapped[str] = mapped_column(Text, default="", server_default="")
    funds_raised: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0.00"), server_default="0", nullable=False
    )
    funds_received: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0.00"), server_default="0", nullable=False
    )
    expenditure: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0.00"), server_default="0", nullable=False
    )
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    status: Mapped[str] = mapped_column(
        String(20), default="SUBMITTED", server_default="SUBMITTED"
    )
    workflow_stage: Mapped[str] = mapped_column(
        String(30), default="ADMIN_REVIEW", server_default="ADMIN_REVIEW"
    )
    returned_from_stage: Mapped[str | None] = mapped_column(String(30))
    review_comment: Mapped[str | None] = mapped_column(Text)
    reviewed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    first_review_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    change_requested_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )
    last_edited_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resubmitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    submission_history: Mapped[list[dict]] = mapped_column(
        JSONB, default=list, server_default=text("'[]'::jsonb"), deferred=True
    )

    event: Mapped[Event] = relationship(back_populates="report")
    attachments: Mapped[list["EventReportFile"]] = relationship(
        back_populates="report", cascade="all, delete-orphan", passive_deletes=True
    )

    __table_args__ = (
        UniqueConstraint("event_id"),
        CheckConstraint(
            "length(btrim(event_summary)) BETWEEN 0 AND 500000",
            name="ck_event_reports_summary",
        ),
        CheckConstraint(
            "length(btrim(results_challenges)) BETWEEN 0 AND 500000",
            name="ck_event_reports_results",
        ),
        CheckConstraint(
            "funds_raised >= 0 AND funds_received >= 0 AND expenditure >= 0",
            name="ck_event_reports_budget_nonnegative",
        ),
        CheckConstraint(
            "status IN ('DRAFT','SUBMITTED','RETURNED','APPROVED')",
            name="ck_event_reports_workflow_status",
        ),
        CheckConstraint(
            "workflow_stage IN ('DRAFT','DZONGKHAG_REVIEW','ADMIN_REVIEW','COMPLETE')",
            name="ck_event_reports_workflow_stage",
        ),
        Index("ix_event_reports_workflow", "status", "workflow_stage"),
    )


class EventReportAction(Base):
    """Submission timeline shown on a report, kept apart from audit retention."""

    __tablename__ = "event_report_actions"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    report_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("event_reports.id", ondelete="CASCADE")
    )
    action: Mapped[str] = mapped_column(String(20))
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        CheckConstraint(
            "action IN ('submit','resubmit','return')",
            name="ck_event_report_actions_action",
        ),
        Index("ix_event_report_actions_report_time", "report_id", "occurred_at"),
    )


class EventReportFile(Base):
    __tablename__ = "event_report_files"

    report_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("event_reports.id", ondelete="CASCADE"), primary_key=True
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

    report: Mapped[EventReport] = relationship(back_populates="attachments")
    file: Mapped["File"] = relationship()
