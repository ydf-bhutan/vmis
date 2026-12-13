"""Immutable certificate issuance snapshots and verification state."""

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class EventCertificate(Base):
    __tablename__ = "event_certificates"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    event_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("events.id", ondelete="RESTRICT")
    )
    registration_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("event_registrations.id", ondelete="RESTRICT")
    )
    badge_award_id: Mapped[uuid.UUID | None] = mapped_column()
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
    issued_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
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
        UniqueConstraint("badge_award_id", name="uq_certificate_badge_award"),
        ForeignKeyConstraint(
            ["badge_award_id", "volunteer_user_id"],
            ["volunteer_awards.id", "volunteer_awards.volunteer_user_id"],
            name="fk_certificate_badge_award_owner",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "(event_id IS NOT NULL AND registration_id IS NOT NULL "
            "AND issued_by_user_id IS NOT NULL AND badge_award_id IS NULL) OR "
            "(event_id IS NULL AND registration_id IS NULL AND badge_award_id IS NOT NULL)",
            name="ck_certificate_source",
        ),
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


class EventCertificateRequest(Base):
    __tablename__ = "event_certificate_requests"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    event_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("events.id", ondelete="RESTRICT")
    )
    requested_by_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    rationale: Mapped[str] = mapped_column(String(2000))
    requested_recipient_count: Mapped[int] = mapped_column(Integer)
    decision: Mapped[str] = mapped_column(String(12), default="PENDING")
    decided_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    rejection_reason: Mapped[str | None] = mapped_column(String(2000))
    generation_status: Mapped[str | None] = mapped_column(String(12))
    issued_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    template_version_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("event_certificate_template_versions.id", ondelete="RESTRICT")
    )

    __table_args__ = (
        UniqueConstraint("id", "event_id", name="uq_certificate_request_event"),
        CheckConstraint(
            "(decision = 'PENDING' AND decided_at IS NULL AND decided_by_user_id IS NULL "
            "AND rejection_reason IS NULL AND generation_status IS NULL) OR "
            "(decision = 'REJECTED' AND decided_at IS NOT NULL AND decided_by_user_id IS NOT NULL "
            "AND rejection_reason IS NOT NULL AND generation_status IS NULL) OR "
            "(decision = 'APPROVED' AND decided_at IS NOT NULL AND decided_by_user_id IS NOT NULL "
            "AND rejection_reason IS NULL AND generation_status IS NOT NULL "
            "AND generation_status IN ('ISSUING', 'ISSUED', 'FAILED'))",
            name="ck_certificate_request_decision",
        ),
        Index(
            "uq_certificate_request_open",
            "event_id",
            unique=True,
            postgresql_where=text("decision IN ('PENDING', 'APPROVED')"),
        ),
        Index("ix_certificate_request_event_history", "event_id", "requested_at", "id"),
        Index("ix_certificate_request_queue", "decision", "requested_at", "id"),
        Index(
            "ix_certificate_request_generation", "generation_status", "decided_at", "id"
        ),
    )


class EventCertificateRecipient(Base):
    __tablename__ = "event_certificate_recipients"

    request_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    registration_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    event_id: Mapped[uuid.UUID] = mapped_column()
    verified_hours: Mapped[Decimal] = mapped_column(Numeric(8, 2))

    __table_args__ = (
        ForeignKeyConstraint(
            ["request_id", "event_id"],
            ["event_certificate_requests.id", "event_certificate_requests.event_id"],
            name="fk_certificate_recipient_request",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["registration_id", "event_id"],
            ["event_registrations.id", "event_registrations.event_id"],
            name="fk_certificate_recipient_registration",
            ondelete="RESTRICT",
        ),
        Index("ix_certificate_recipient_registration", "registration_id"),
    )
