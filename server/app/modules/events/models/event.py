import uuid
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.shared.workflow_models import IdentityTimestamps

if TYPE_CHECKING:
    from app.modules.event_types.models.event_type import EventType
    from app.modules.events.models.approval import EventApprovalRequest
    from app.modules.events.models.audience import (
        EventAudienceUser,
        EventDzongkhag,
        EventOrganization,
    )
    from app.modules.events.models.certificate_template import (
        EventCertificateTemplateVersion,
    )
    from app.modules.events.models.classification import (
        EventFocusArea,
        EventGnhPillar,
        EventRequiredSkill,
        EventSdg,
    )
    from app.modules.events.models.file import EventFile
    from app.modules.events.models.registration import EventRegistration
    from app.modules.events.models.report import EventReport
    from app.modules.events.models.session import EventSession
    from app.modules.files.models.file import File


class Event(IdentityTimestamps, Base):
    __tablename__ = "events"

    title: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text)
    event_type_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("event_types.id", ondelete="RESTRICT"), index=True
    )
    created_by_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), index=True
    )
    banner_file_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("files.id", ondelete="RESTRICT"), nullable=True
    )
    # Built-in banner artwork used when no banner image is uploaded.
    banner_theme: Mapped[str | None] = mapped_column(String(40), nullable=True)
    certificate_template_version_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("event_certificate_template_versions.id", ondelete="RESTRICT"),
        nullable=True,
    )
    timezone_name: Mapped[str] = mapped_column(
        String(64), default="Asia/Thimphu", server_default="Asia/Thimphu"
    )
    feedback_questions: Mapped[list[dict]] = mapped_column(
        JSONB, default=list, server_default=text("'[]'::jsonb"), nullable=False
    )
    start_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    end_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    service_hours: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    registration_closes_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )
    participation_format: Mapped[str] = mapped_column(
        String(20), default="IN_PERSON", server_default="IN_PERSON"
    )
    venue_name: Mapped[str | None] = mapped_column(Text)
    meeting_platform: Mapped[str | None] = mapped_column(String(20))
    meeting_platform_name: Mapped[str | None] = mapped_column(String(100))
    meeting_link: Mapped[str | None] = mapped_column(String(2048))
    address: Mapped[str | None] = mapped_column(Text)
    capacity: Mapped[int | None] = mapped_column(Integer)
    min_age: Mapped[int | None] = mapped_column(Integer)
    max_age: Mapped[int | None] = mapped_column(Integer)
    allowed_gender: Mapped[str] = mapped_column(
        String(20), default="ALL", server_default="ALL"
    )
    allowance_provided: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false")
    )
    allowance_amount: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    allowance_payment_basis: Mapped[str | None] = mapped_column(String(20))
    visibility_scope: Mapped[str] = mapped_column(
        String(30), default="ALL_VOLUNTEERS", server_default="ALL_VOLUNTEERS"
    )
    status: Mapped[str] = mapped_column(
        String(30), default="DRAFT", server_default="DRAFT", index=True
    )
    approval_status: Mapped[str] = mapped_column(
        String(20), default="NOT_SUBMITTED", server_default="NOT_SUBMITTED"
    )
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancellation_reason: Mapped[str | None] = mapped_column(Text)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # The deadline in force when registration was closed early; reopening
    # restores it. Cleared when the deadline is edited.
    registration_scheduled_closes_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )
    attendance_finalized_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )

    event_type: Mapped["EventType"] = relationship()
    certificate_template_version: Mapped["EventCertificateTemplateVersion | None"] = (
        relationship(foreign_keys=[certificate_template_version_id])
    )
    banner_image_file: Mapped["File | None"] = relationship(
        foreign_keys=[banner_file_id]
    )
    skill_links: Mapped[list["EventRequiredSkill"]] = relationship(
        back_populates="event", cascade="all, delete-orphan", passive_deletes=True
    )
    focus_area_links: Mapped[list["EventFocusArea"]] = relationship(
        back_populates="event", cascade="all, delete-orphan", passive_deletes=True
    )
    sdg_links: Mapped[list["EventSdg"]] = relationship(
        back_populates="event", cascade="all, delete-orphan", passive_deletes=True
    )
    gnh_pillar_links: Mapped[list["EventGnhPillar"]] = relationship(
        back_populates="event", cascade="all, delete-orphan", passive_deletes=True
    )
    audience_user_links: Mapped[list["EventAudienceUser"]] = relationship(
        cascade="all, delete-orphan"
    )
    organization_links: Mapped[list["EventOrganization"]] = relationship(
        back_populates="event", cascade="all, delete-orphan", passive_deletes=True
    )
    dzongkhag_links: Mapped[list["EventDzongkhag"]] = relationship(
        back_populates="event", cascade="all, delete-orphan", passive_deletes=True
    )
    file_links: Mapped[list["EventFile"]] = relationship(
        back_populates="event", cascade="all, delete-orphan", passive_deletes=True
    )
    approval_requests: Mapped[list["EventApprovalRequest"]] = relationship(
        back_populates="event",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="EventApprovalRequest.submitted_at",
    )
    registrations: Mapped[list["EventRegistration"]] = relationship(
        back_populates="event", cascade="all, delete-orphan", passive_deletes=True
    )
    sessions: Mapped[list["EventSession"]] = relationship(
        back_populates="event",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="EventSession.session_order",
    )
    report: Mapped["EventReport | None"] = relationship(
        back_populates="event",
        cascade="all, delete-orphan",
        passive_deletes=True,
        uselist=False,
    )

    __table_args__ = (
        CheckConstraint(
            "length(btrim(title)) BETWEEN 1 AND 255", name="ck_events_title"
        ),
        CheckConstraint(
            "description IS NULL OR length(description) <= 500000",
            name="ck_events_description",
        ),
        CheckConstraint(
            "participation_format IN ('IN_PERSON','VIRTUAL','HYBRID')",
            name="ck_events_format",
        ),
        CheckConstraint(
            "meeting_platform IS NULL OR meeting_platform IN ('GOOGLE_MEET','ZOOM','OTHER')",
            name="ck_events_meeting_platform",
        ),
        CheckConstraint(
            "allowed_gender IN ('ALL','FEMALE','MALE','OTHER','PREFER_NOT_TO_SAY')",
            name="ck_events_allowed_gender",
        ),
        CheckConstraint(
            "visibility_scope IN ('ALL_VOLUNTEERS','RESTRICTED')",
            name="ck_events_visibility",
        ),
        CheckConstraint(
            "registration_scheduled_closes_at IS NULL OR "
            "registration_scheduled_closes_at > registration_closes_at",
            name="ck_events_registration_scheduled_close",
        ),
        CheckConstraint(
            "status IN ('DRAFT','PENDING_APPROVAL','OPEN','REJECTED','COMPLETED','CANCELLED','ARCHIVED')",
            name="ck_events_status",
        ),
        CheckConstraint(
            "approval_status IN ('NOT_SUBMITTED','PENDING','APPROVED','REJECTED')",
            name="ck_events_approval_status",
        ),
        CheckConstraint(
            "capacity IS NULL OR capacity BETWEEN 1 AND 50000",
            name="ck_events_capacity",
        ),
        CheckConstraint(
            "min_age IS NULL OR min_age BETWEEN 0 AND 120", name="ck_events_min_age"
        ),
        CheckConstraint(
            "max_age IS NULL OR max_age BETWEEN 0 AND 120", name="ck_events_max_age"
        ),
        CheckConstraint(
            "allowance_amount IS NULL OR allowance_amount > 0",
            name="ck_events_allowance_amount_positive",
        ),
        CheckConstraint(
            "allowance_payment_basis IS NULL OR allowance_payment_basis IN ('FIXED_AMOUNT','PER_DAY','PER_HOUR')",
            name="ck_events_allowance_payment_basis",
        ),
        CheckConstraint(
            "allowance_provided OR (allowance_amount IS NULL AND allowance_payment_basis IS NULL)",
            name="ck_events_allowance_disabled_details",
        ),
        CheckConstraint(
            "start_at IS NULL OR end_at IS NULL OR end_at > start_at",
            name="ck_events_time_order",
        ),
        CheckConstraint(
            "service_hours IS NULL OR service_hours > 0",
            name="ck_events_service_hours_positive",
        ),
        Index("ix_events_status_start", "status", "start_at"),
        Index(
            "ix_events_attendance_due",
            "end_at",
            "id",
            postgresql_where=text(
                "attendance_finalized_at IS NULL AND published_at IS NOT NULL "
                "AND cancelled_at IS NULL AND status IN ('OPEN', 'COMPLETED')"
            ),
        ),
        Index("ix_events_creator_created", "created_by_user_id", "created_at"),
        Index("ix_events_banner_file_id", "banner_file_id"),
        Index(
            "ix_events_certificate_template_version_id",
            "certificate_template_version_id",
        ),
    )
