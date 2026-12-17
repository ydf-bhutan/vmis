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
    LargeBinary,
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
    # Short public identifier printed on the certificate, e.g. YVIA-2026-K7Q4-M9XD.
    certificate_code: Mapped[str] = mapped_column(String(24), nullable=False)
    snapshot: Mapped[dict] = mapped_column(JSONB, nullable=False)
    cid_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    cid_hash_key_id: Mapped[str] = mapped_column(
        String(16), nullable=False, default="jwt", server_default="jwt"
    )
    # PENDING: signed, PDF not yet stored (hidden from the volunteer).
    # READY: PDF stored and fingerprinted. LEGACY: issued before stored PDFs;
    # the PDF is rendered from the v1 snapshot and stored on first request.
    pdf_status: Mapped[str] = mapped_column(
        String(10), nullable=False, default="PENDING", server_default="PENDING"
    )
    pdf_sha256: Mapped[str | None] = mapped_column(String(64))
    pdf_attempts: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    pdf_retry_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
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
        UniqueConstraint("certificate_code", name="uq_event_certificate_code"),
        CheckConstraint(
            "pdf_status IN ('PENDING', 'READY', 'LEGACY')",
            name="ck_event_certificate_pdf_status",
        ),
        CheckConstraint(
            "(pdf_status = 'READY') = (pdf_sha256 IS NOT NULL)",
            name="ck_event_certificate_pdf_ready",
        ),
        CheckConstraint(
            "pdf_sha256 IS NULL OR pdf_sha256 ~ '^[a-f0-9]{64}$'",
            name="ck_event_certificate_pdf_sha256",
        ),
        Index("ix_event_certificate_volunteer", "volunteer_user_id", "issued_at"),
        Index("ix_event_certificates_event_id", "event_id"),
        Index(
            "ix_event_certificate_pdf_pending",
            "pdf_retry_at",
            postgresql_where=text("pdf_status = 'PENDING'"),
        ),
    )


class EventCertificateDocument(Base):
    """The issued PDF, stored once so every download is byte-for-byte identical."""

    __tablename__ = "event_certificate_documents"

    certificate_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("event_certificates.id", ondelete="RESTRICT"), primary_key=True
    )
    content: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    __table_args__ = (
        CheckConstraint(
            "size_bytes > 0 AND size_bytes <= 5242880",
            name="ck_event_certificate_document_size",
        ),
        CheckConstraint(
            "sha256 ~ '^[a-f0-9]{64}$'", name="ck_event_certificate_document_sha256"
        ),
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
    issued_directly: Mapped[bool] = mapped_column(
        default=False, server_default=text("false")
    )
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
        CheckConstraint(
            "NOT issued_directly OR "
            "(decision = 'APPROVED' AND decided_by_user_id = requested_by_user_id)",
            name="ck_certificate_request_direct",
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
