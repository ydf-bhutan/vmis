import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.modules.events.models.event import Event
from app.shared.workflow_models import IdentityTimestamps


class EventApprovalRequest(IdentityTimestamps, Base):
    __tablename__ = "event_approval_requests"
    event_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE")
    )
    submitted_by_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    reviewed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    request_type: Mapped[str] = mapped_column(
        String(30), default="PUBLICATION", server_default="PUBLICATION"
    )
    proposed_data: Mapped[dict | None] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(String(20), default="PENDING")
    comment: Mapped[str | None] = mapped_column(String(2000))
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    event: Mapped[Event] = relationship(back_populates="approval_requests")
    actions: Mapped[list["EventApprovalAction"]] = relationship(
        back_populates="approval_request",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    __table_args__ = (
        CheckConstraint(
            "request_type IN ('PUBLICATION','CHANGE')",
            name="ck_event_approval_request_type",
        ),
        CheckConstraint(
            "status IN ('PENDING','APPROVED','REJECTED')",
            name="ck_event_approval_request_status",
        ),
        Index("ix_event_approval_requests_event_created", "event_id", "created_at"),
    )


class EventApprovalAction(IdentityTimestamps, Base):
    __tablename__ = "event_approval_actions"
    approval_request_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("event_approval_requests.id", ondelete="CASCADE"), index=True
    )
    actor_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    action: Mapped[str] = mapped_column(String(20))
    comment: Mapped[str | None] = mapped_column(String(2000))
    approval_request: Mapped[EventApprovalRequest] = relationship(
        back_populates="actions"
    )
    __table_args__ = (
        CheckConstraint(
            "action IN ('APPROVED','REJECTED')", name="ck_event_approval_action"
        ),
    )
