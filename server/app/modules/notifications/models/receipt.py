import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.modules.notifications.models.message import NotificationMessage
from app.shared.workflow_models import IdentityTimestamps


class NotificationReceipt(IdentityTimestamps, Base):
    __tablename__ = "notification_receipts"
    message_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("notification_messages.id", ondelete="CASCADE")
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE")
    )
    in_app: Mapped[bool] = mapped_column(default=True, server_default=text("true"))
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    dismissed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    signaled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    email_job_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("email_jobs.id", ondelete="SET NULL")
    )
    message: Mapped[NotificationMessage] = relationship()
    __table_args__ = (
        Index(
            "ix_notification_receipts_email_job",
            "email_job_id",
            postgresql_where=text("email_job_id IS NOT NULL"),
        ),
        Index("ix_notification_receipts_retention", "created_at"),
        UniqueConstraint("message_id", "user_id", name="uq_notification_recipient"),
        Index(
            "ix_notification_inbox",
            "user_id",
            "created_at",
            "id",
            postgresql_where=text("in_app AND dismissed_at IS NULL"),
        ),
        Index(
            "ix_notification_unread",
            "user_id",
            postgresql_where=text(
                "in_app AND read_at IS NULL AND dismissed_at IS NULL"
            ),
        ),
        Index(
            "ix_notification_signals",
            "created_at",
            postgresql_where=text("in_app AND signaled_at IS NULL"),
        ),
    )
