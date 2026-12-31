import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    false,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class EventSettings(Base):
    """Singleton row for programme-wide event settings."""

    __tablename__ = "event_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    auto_finalize_enabled: Mapped[bool] = mapped_column(Boolean)
    auto_finalize_after_days: Mapped[int] = mapped_column(Integer)
    minimum_gap_minutes: Mapped[int] = mapped_column(Integer, server_default="60")
    admins_earn_service_hours: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=false()
    )
    updated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (
        CheckConstraint(
            "minimum_gap_minutes BETWEEN 0 AND 1440", name="ck_event_settings_gap"
        ),
        CheckConstraint("id = 1 AND version > 0", name="ck_event_settings_singleton"),
        CheckConstraint(
            "auto_finalize_after_days BETWEEN 1 AND 90",
            name="ck_event_settings_finalize_days",
        ),
    )
