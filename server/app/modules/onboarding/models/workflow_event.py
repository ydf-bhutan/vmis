import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Index, String, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class WorkflowEvent(Base):
    """Transactional outbox dispatched by the standalone email delivery worker."""

    __tablename__ = "workflow_events"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    topic: Mapped[str] = mapped_column(String(100))
    recipient_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    dispatch_status: Mapped[str] = mapped_column(
        String(20), default="PENDING", server_default="PENDING"
    )
    dispatch_error_code: Mapped[str | None] = mapped_column(String(50))
    dispatch_attempts: Mapped[int] = mapped_column(default=0, server_default="0")
    dispatch_retry_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    notification_cursor: Mapped[uuid.UUID | None] = mapped_column()
    notification_recipient_count: Mapped[int] = mapped_column(
        default=0, server_default="0"
    )
    __table_args__ = (
        Index(
            "ix_workflow_verification_dispatch",
            "created_at",
            "id",
            postgresql_where=text(
                "processed_at IS NULL AND topic = 'email.VERIFICATION_REQUESTED'"
            ),
        ),
        Index(
            "ix_workflow_events_retention",
            "created_at",
            postgresql_where=text("processed_at IS NOT NULL"),
        ),
        Index(
            "ix_workflow_events_dispatch",
            "created_at",
            postgresql_where=text("processed_at IS NULL"),
        ),
        Index(
            "ix_workflow_events_pending",
            "created_at",
            postgresql_where=text("delivered_at IS NULL"),
        ),
    )
