import uuid
from datetime import datetime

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
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class EmailVerification(Base):
    __tablename__ = "email_verifications"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE")
    )
    email: Mapped[str] = mapped_column(String(255))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    failed_attempts: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    __table_args__ = (
        Index(
            "uq_email_verifications_open_user",
            "user_id",
            unique=True,
            postgresql_where=text("consumed_at IS NULL"),
        ),
        CheckConstraint(
            "failed_attempts BETWEEN 0 AND 5", name="ck_email_verification_attempts"
        ),
        Index("ix_email_verifications_user_expiry", "user_id", "expires_at"),
        Index("ix_email_verifications_user_created", "user_id", "created_at"),
        CheckConstraint("expires_at > created_at", name="ck_email_verification_expiry"),
    )
