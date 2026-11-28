import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, Index, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.shared.workflow_models import IdentityTimestamps


class NotificationMessage(IdentityTimestamps, Base):
    __tablename__ = "notification_messages"
    idempotency_key: Mapped[str] = mapped_column(String(200), unique=True)
    fingerprint: Mapped[str] = mapped_column(String(64))
    type: Mapped[str] = mapped_column(String(100))
    category: Mapped[str] = mapped_column(String(30))
    title: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(Text)
    action_path: Mapped[str | None] = mapped_column(String(1000))
    email_subject: Mapped[str | None] = mapped_column(String(200))
    email_body: Mapped[str | None] = mapped_column(Text)
    channels: Mapped[list[str]] = mapped_column(JSONB)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    workflow_event_id: Mapped[uuid.UUID | None] = mapped_column()
    __table_args__ = (
        Index("ix_notification_messages_retention", "created_at"),
        CheckConstraint(
            "category IN ('SYSTEM','WORKFLOW','EVENT','RECOGNITION')",
            name="ck_notification_category",
        ),
    )
