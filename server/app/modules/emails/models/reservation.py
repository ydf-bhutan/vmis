import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Index, String, false, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class EmailSendReservation(Base):
    """Shared rolling quota ledger; intentionally independent of job retention."""

    __tablename__ = "email_send_reservations"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    sender_scope: Mapped[str] = mapped_column(String(64))
    critical: Mapped[bool] = mapped_column(Boolean, server_default=false())
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    __table_args__ = (
        Index("ix_email_reservations_expiry", "created_at"),
        Index("ix_email_reservations_scope_time", "sender_scope", "created_at"),
    )
