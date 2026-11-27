"""Immutable certificate issuance snapshots and verification state."""

import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class EventCertificate(Base):
    __tablename__ = "event_certificates"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    event_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("events.id", ondelete="RESTRICT"), nullable=False
    )
    registration_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("event_registrations.id", ondelete="RESTRICT"), nullable=False
    )
    volunteer_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    template_version_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("event_certificate_template_versions.id", ondelete="RESTRICT"),
        nullable=False,
    )
    snapshot: Mapped[dict] = mapped_column(JSONB, nullable=False)
    cid_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    signature: Mapped[str] = mapped_column(Text, nullable=False)
    signature_algorithm: Mapped[str] = mapped_column(String(30), nullable=False)
    public_key_pem: Mapped[str] = mapped_column(Text, nullable=False)
    key_id: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="ISSUED")
    issued_by_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    issued_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    revoked_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revocation_reason: Mapped[str | None] = mapped_column(String(2000))

    __table_args__ = (
        ForeignKeyConstraint(
            ["registration_id", "event_id", "volunteer_user_id"],
            [
                "event_registrations.id",
                "event_registrations.event_id",
                "event_registrations.volunteer_user_id",
            ],
            name="fk_certificate_registration_identity",
            ondelete="RESTRICT",
        ),
        UniqueConstraint("registration_id", name="uq_event_certificate_registration"),
        CheckConstraint(
            "status IN ('ISSUED', 'REVOKED')", name="ck_event_certificate_status"
        ),
        CheckConstraint(
            "(status = 'ISSUED' AND revoked_at IS NULL) OR (status = 'REVOKED' AND revoked_at IS NOT NULL)",
            name="ck_event_certificate_revocation_state",
        ),
        Index("ix_event_certificate_volunteer", "volunteer_user_id", "issued_at"),
        Index("ix_event_certificates_event_id", "event_id"),
    )
