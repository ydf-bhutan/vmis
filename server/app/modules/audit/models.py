import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, Index, String, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column()
    actor_type: Mapped[str | None] = mapped_column(String(12))
    actor_snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    target_snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    action: Mapped[str] = mapped_column(String(100))
    entity_type: Mapped[str] = mapped_column(String(100))
    entity_id: Mapped[uuid.UUID] = mapped_column()
    changes: Mapped[dict[str, Any]] = mapped_column(JSONB)
    outcome: Mapped[str | None] = mapped_column(String(12))
    reason_code: Mapped[str | None] = mapped_column(String(80))
    correlation_id: Mapped[uuid.UUID | None] = mapped_column()
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    __table_args__ = (
        Index("ix_audit_entity_time", "entity_type", "entity_id", "created_at"),
        Index("ix_audit_time_id", "created_at", "id"),
        Index("ix_audit_action_time", "action", "created_at"),
        Index("ix_audit_actor_time", "actor_user_id", "created_at"),
        Index("ix_audit_target_time", "entity_id", "created_at"),
        Index("ix_audit_outcome_time", "outcome", "created_at"),
    )


class AuditOutbox(Base):
    __tablename__ = "audit_outbox"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB)
    enqueued_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    available_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    attempts: Mapped[int] = mapped_column(server_default=text("0"))
    failed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    failure_code: Mapped[str | None] = mapped_column(String(40))

    __table_args__ = (
        Index(
            "ix_audit_outbox_ready",
            "available_at",
            "id",
            postgresql_where=text("failed_at IS NULL"),
        ),
    )


class AuditRetentionSettings(Base):
    __tablename__ = "audit_retention_settings"
    id: Mapped[int] = mapped_column(primary_key=True)
    version: Mapped[int]
    retention_days: Mapped[int]
    enabled: Mapped[bool]
    schedule: Mapped[str] = mapped_column(String(12))
    next_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    __table_args__ = (
        CheckConstraint(
            "id = 1 AND version > 0 AND retention_days BETWEEN 7 AND 3650",
            name="ck_audit_retention_settings",
        ),
    )


class AuditCleanupRun(Base):
    __tablename__ = "audit_cleanup_runs"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    policy_version: Mapped[int]
    scheduled_for: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), unique=True
    )
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    cutoff: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(12))
    deleted_count: Mapped[int]
    failure_code: Mapped[str | None] = mapped_column(String(80))
    __table_args__ = (Index("ix_audit_cleanup_status_time", "status", "started_at"),)
