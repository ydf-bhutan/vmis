import uuid
from datetime import date, datetime

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.shared.workflow_models import IdentityTimestamps


class ConsolidatedReport(IdentityTimestamps, Base):
    """A Dzongkhag report consolidating reviewed event reports for one period."""

    __tablename__ = "consolidated_reports"

    dzongkhag_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("locations.id", ondelete="RESTRICT")
    )
    submitted_by_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    title: Mapped[str] = mapped_column(String(200))
    date_from: Mapped[date] = mapped_column(Date)
    date_to: Mapped[date] = mapped_column(Date)
    activities: Mapped[str] = mapped_column(Text, default="", server_default="")
    achievements: Mapped[str] = mapped_column(Text, default="", server_default="")
    challenges: Mapped[str] = mapped_column(Text, default="", server_default="")
    recommendations: Mapped[str] = mapped_column(Text, default="", server_default="")
    remarks: Mapped[str] = mapped_column(Text, default="", server_default="")
    status: Mapped[str] = mapped_column(
        String(20), default="DRAFT", server_default="DRAFT"
    )
    review_comment: Mapped[str | None] = mapped_column(Text)
    reviewed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        CheckConstraint("date_from <= date_to", name="ck_consolidated_reports_period"),
        CheckConstraint(
            "char_length(btrim(title)) BETWEEN 1 AND 200",
            name="ck_consolidated_reports_title",
        ),
        CheckConstraint(
            "status IN ('DRAFT','SUBMITTED','RETURNED','APPROVED')",
            name="ck_consolidated_reports_status",
        ),
        Index(
            "uq_dzongkhag_report_period",
            "dzongkhag_id",
            "date_from",
            "date_to",
            unique=True,
        ),
    )


class ConsolidatedReportSource(Base):
    __tablename__ = "consolidated_report_sources"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    consolidated_report_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("consolidated_reports.id", ondelete="CASCADE")
    )
    event_report_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("event_reports.id", ondelete="RESTRICT")
    )

    __table_args__ = (
        UniqueConstraint(
            "consolidated_report_id",
            "event_report_id",
            name="uq_consolidated_report_event_report",
        ),
        Index("ix_consolidated_report_sources_event_report", "event_report_id"),
    )


class SystemReport(IdentityTimestamps, Base):
    """Administrator-authored report with a database-generated data snapshot."""

    __tablename__ = "system_reports"

    created_by_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    title: Mapped[str] = mapped_column(String(200))
    date_from: Mapped[date] = mapped_column(Date)
    date_to: Mapped[date] = mapped_column(Date)
    period: Mapped[str] = mapped_column(String(20))
    conclusions: Mapped[str] = mapped_column(Text, default="", server_default="")
    snapshot: Mapped[dict] = mapped_column(JSONB, nullable=False)
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        CheckConstraint("date_from <= date_to", name="ck_system_reports_period"),
        CheckConstraint(
            "char_length(btrim(title)) BETWEEN 1 AND 200",
            name="ck_system_reports_title",
        ),
        CheckConstraint(
            "period IN ('daily','weekly','monthly','yearly')",
            name="ck_system_reports_period_type",
        ),
        Index("ix_system_reports_updated_at", "updated_at"),
    )
