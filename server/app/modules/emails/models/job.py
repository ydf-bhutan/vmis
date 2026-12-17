import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.shared.workflow_models import IdentityTimestamps


class EmailJob(IdentityTimestamps, Base):
    __tablename__ = "email_jobs"
    idempotency_key: Mapped[str] = mapped_column(String(200), unique=True)
    recipient_email: Mapped[str] = mapped_column(String(255))
    recipient_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    workflow_event_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("workflow_events.id", ondelete="RESTRICT")
    )
    template_name: Mapped[str] = mapped_column(String(50))
    context: Mapped[dict[str, Any]] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(
        String(20), default="PENDING", server_default="PENDING"
    )
    attempts: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    available_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    lease_owner: Mapped[uuid.UUID | None] = mapped_column()
    lease_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    priority: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    broker_token: Mapped[uuid.UUID | None] = mapped_column()
    broker_lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error_code: Mapped[str | None] = mapped_column(String(50))
    __table_args__ = (
        CheckConstraint(
            "status IN ('PENDING','PROCESSING','SENT','FAILED','CANCELLED')",
            name="ck_email_job_status",
        ),
        CheckConstraint("attempts >= 0", name="ck_email_job_attempts"),
        CheckConstraint(
            "(status = 'PROCESSING') = (lease_owner IS NOT NULL AND lease_expires_at IS NOT NULL)",
            name="ck_email_job_lease",
        ),
        CheckConstraint(
            "(status = 'SENT') = (sent_at IS NOT NULL)", name="ck_email_job_sent"
        ),
        Index(
            "ix_email_jobs_available",
            "available_at",
            "id",
            postgresql_where=text("status = 'PENDING'"),
        ),
        Index(
            "ix_email_jobs_expired_lease",
            "lease_expires_at",
            postgresql_where=text("status = 'PROCESSING'"),
        ),
        Index("ix_email_jobs_event", "workflow_event_id"),
        Index(
            "ix_email_jobs_broker_due",
            text("priority DESC"),
            "available_at",
            "id",
            postgresql_where=text("status='PENDING'"),
        ),
        Index(
            "ix_email_jobs_broker_inflight",
            "broker_lease_until",
            postgresql_where=text("broker_lease_until IS NOT NULL"),
        ),
        Index("ix_email_jobs_status_created", "status", "created_at"),
    )
