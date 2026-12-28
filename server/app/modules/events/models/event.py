import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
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
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.shared.workflow_models import IdentityTimestamps

if TYPE_CHECKING:
    from app.modules.event_types.models.event_type import EventType
    from app.modules.files.models.file import File
    from app.modules.focus_areas.models.focus_area import FocusArea
    from app.modules.gnh_pillars.models.gnh_pillar import GnhPillar
    from app.modules.locations.models.location import Location
    from app.modules.organizations.models.organization import Organization
    from app.modules.sdgs.models.sdg import Sdg
    from app.modules.skills.models.skill import Skill
    from app.modules.users.models.user import User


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


class EventRequiredSkill(Base):
    __tablename__ = "event_required_skills"
    event_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"), primary_key=True
    )
    skill_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("skills.id", ondelete="RESTRICT"), primary_key=True, index=True
    )
    is_required: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=text("true")
    )
    event: Mapped[Event] = relationship(back_populates="skill_links")
    skill: Mapped["Skill"] = relationship()


class EventFocusArea(Base):
    __tablename__ = "event_focus_areas"
    event_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"), primary_key=True
    )
    focus_area_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("focus_areas.id", ondelete="RESTRICT"), primary_key=True, index=True
    )
    event: Mapped[Event] = relationship(back_populates="focus_area_links")
    focus_area: Mapped["FocusArea"] = relationship()


class EventSdg(Base):
    __tablename__ = "event_sdgs"
    event_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"), primary_key=True
    )
    sdg_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("sdgs.id", ondelete="RESTRICT"), primary_key=True, index=True
    )
    event: Mapped[Event] = relationship(back_populates="sdg_links")
    sdg: Mapped["Sdg"] = relationship()


class EventGnhPillar(Base):
    __tablename__ = "event_gnh_pillars"
    event_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"), primary_key=True
    )
    gnh_pillar_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("gnh_pillars.id", ondelete="RESTRICT"), primary_key=True, index=True
    )
    event: Mapped[Event] = relationship(back_populates="gnh_pillar_links")
    gnh_pillar: Mapped["GnhPillar"] = relationship()


class EventAudienceUser(Base):
    __tablename__ = "event_audience_users"
    event_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    user: Mapped["User"] = relationship()


class EventOrganization(Base):
    __tablename__ = "event_organizations"
    event_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"), primary_key=True
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="RESTRICT"),
        primary_key=True,
        index=True,
    )
    event: Mapped[Event] = relationship(back_populates="organization_links")
    organization: Mapped["Organization"] = relationship()


class EventDzongkhag(Base):
    __tablename__ = "event_dzongkhags"
    event_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"), primary_key=True
    )
    dzongkhag_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("locations.id", ondelete="RESTRICT"), primary_key=True, index=True
    )
    event: Mapped[Event] = relationship(back_populates="dzongkhag_links")
    dzongkhag: Mapped["Location"] = relationship()


class EventFile(Base):
    __tablename__ = "event_files"
    event_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"), primary_key=True
    )
    file_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("files.id", ondelete="RESTRICT"), primary_key=True, index=True
    )
    uploaded_by_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    event: Mapped[Event] = relationship(back_populates="file_links")
    file: Mapped["File"] = relationship()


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


class EventReport(IdentityTimestamps, Base):
    __tablename__ = "event_reports"

    event_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE")
    )
    submitted_by_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    event_summary: Mapped[str] = mapped_column(Text)
    results_challenges: Mapped[str] = mapped_column(Text)
    activity_partners: Mapped[str] = mapped_column(Text, default="", server_default="")
    activity_key_outcomes: Mapped[str] = mapped_column(
        Text, default="", server_default=""
    )
    initiative_name: Mapped[str] = mapped_column(Text, default="", server_default="")
    initiative_objective: Mapped[str] = mapped_column(
        Text, default="", server_default=""
    )
    initiative_outcome: Mapped[str] = mapped_column(Text, default="", server_default="")
    initiative_value_addition: Mapped[str] = mapped_column(
        Text, default="", server_default=""
    )
    initiative_status: Mapped[str] = mapped_column(
        String(20), default="", server_default=""
    )
    initiative_ydf_alignment: Mapped[str] = mapped_column(
        Text, default="", server_default=""
    )
    challenges_risks: Mapped[str] = mapped_column(Text, default="", server_default="")
    opportunities: Mapped[str] = mapped_column(Text, default="", server_default="")
    upcoming_plans: Mapped[str] = mapped_column(Text, default="", server_default="")
    testimonials: Mapped[str] = mapped_column(Text, default="", server_default="")
    media_links: Mapped[str] = mapped_column(Text, default="", server_default="")
    funds_raised: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0.00"), server_default="0", nullable=False
    )
    funds_received: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0.00"), server_default="0", nullable=False
    )
    expenditure: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), default=Decimal("0.00"), server_default="0", nullable=False
    )
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    status: Mapped[str] = mapped_column(
        String(20), default="SUBMITTED", server_default="SUBMITTED"
    )
    workflow_stage: Mapped[str] = mapped_column(
        String(30), default="ADMIN_REVIEW", server_default="ADMIN_REVIEW"
    )
    returned_from_stage: Mapped[str | None] = mapped_column(String(30))
    review_comment: Mapped[str | None] = mapped_column(Text)
    reviewed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    first_review_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    change_requested_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )
    last_edited_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resubmitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    submission_history: Mapped[list[dict]] = mapped_column(
        JSONB, default=list, server_default=text("'[]'::jsonb"), deferred=True
    )

    event: Mapped[Event] = relationship(back_populates="report")
    attachments: Mapped[list["EventReportFile"]] = relationship(
        back_populates="report", cascade="all, delete-orphan", passive_deletes=True
    )

    __table_args__ = (
        UniqueConstraint("event_id"),
        CheckConstraint(
            "length(btrim(event_summary)) BETWEEN 0 AND 500000",
            name="ck_event_reports_summary",
        ),
        CheckConstraint(
            "length(btrim(results_challenges)) BETWEEN 0 AND 500000",
            name="ck_event_reports_results",
        ),
        CheckConstraint(
            "funds_raised >= 0 AND funds_received >= 0 AND expenditure >= 0",
            name="ck_event_reports_budget_nonnegative",
        ),
        CheckConstraint(
            "status IN ('DRAFT','SUBMITTED','RETURNED','APPROVED')",
            name="ck_event_reports_workflow_status",
        ),
        CheckConstraint(
            "workflow_stage IN ('DRAFT','DZONGKHAG_REVIEW','ADMIN_REVIEW','COMPLETE')",
            name="ck_event_reports_workflow_stage",
        ),
        Index("ix_event_reports_workflow", "status", "workflow_stage"),
    )


class EventReportAction(Base):
    """Submission timeline shown on a report, kept apart from audit retention."""

    __tablename__ = "event_report_actions"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    report_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("event_reports.id", ondelete="CASCADE")
    )
    action: Mapped[str] = mapped_column(String(20))
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        CheckConstraint(
            "action IN ('submit','resubmit','return')",
            name="ck_event_report_actions_action",
        ),
        Index("ix_event_report_actions_report_time", "report_id", "occurred_at"),
    )


class EventReportFile(Base):
    __tablename__ = "event_report_files"

    report_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("event_reports.id", ondelete="CASCADE"), primary_key=True
    )
    file_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("files.id", ondelete="RESTRICT"), primary_key=True, index=True
    )
    uploaded_by_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    report: Mapped[EventReport] = relationship(back_populates="attachments")
    file: Mapped["File"] = relationship()


class EventRegistration(IdentityTimestamps, Base):
    __tablename__ = "event_registrations"

    event_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE")
    )

    volunteer_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), index=True
    )
    status: Mapped[str] = mapped_column(
        String(20), default="REGISTERED", server_default="REGISTERED"
    )
    attendance_status: Mapped[str] = mapped_column(
        String(20), default="NOT_MARKED", server_default="NOT_MARKED"
    )
    # Why the place was allowed: an approved volunteer, or staff taking part.
    participation_basis: Mapped[str] = mapped_column(
        String(20), default="VOLUNTEER", server_default="VOLUNTEER"
    )
    attendance_review_required: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false"), nullable=False
    )
    attendance_review_resolved: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false"), nullable=False
    )
    registered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    waitlisted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancellation_reason: Mapped[str | None] = mapped_column(String(2000))
    check_in_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    check_out_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    attendance_updated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )

    event: Mapped["Event"] = relationship(back_populates="registrations")
    volunteer: Mapped["User"] = relationship(foreign_keys=[volunteer_user_id])
    attendance_updated_by: Mapped["User | None"] = relationship(
        foreign_keys=[attendance_updated_by_user_id]
    )
    session_attendance: Mapped[list["EventSessionAttendance"]] = relationship(
        back_populates="registration",
        overlaps="session,attendance",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    __table_args__ = (
        CheckConstraint(
            "cancellation_reason IS NULL OR length(btrim(cancellation_reason)) BETWEEN 3 AND 2000",
            name="ck_event_registrations_cancellation_reason_length",
        ),
        CheckConstraint(
            "status IN ('REGISTERED','WAITLISTED','CANCELLED')",
            name="ck_event_registrations_status",
        ),
        CheckConstraint(
            "attendance_status IN ('NOT_MARKED','PRESENT','ABSENT')",
            name="ck_event_registrations_attendance_status",
        ),
        CheckConstraint(
            "participation_basis IN ('VOLUNTEER','STAFF')",
            name="ck_event_registrations_participation_basis",
        ),
        CheckConstraint(
            "check_out_at IS NULL OR check_in_at IS NOT NULL",
            name="ck_event_registrations_checkout_requires_checkin",
        ),
        UniqueConstraint(
            "event_id",
            "volunteer_user_id",
            name="uq_event_registrations_event_volunteer",
        ),
        UniqueConstraint(
            "id", "event_id", "volunteer_user_id", name="uq_event_registration_identity"
        ),
        UniqueConstraint("id", "event_id", name="uq_event_registration_event"),
        Index("ix_event_registrations_event_status", "event_id", "status"),
        Index(
            "ix_event_registrations_waitlist",
            "event_id",
            "waitlisted_at",
            "id",
            postgresql_where=text("status = 'WAITLISTED'"),
        ),
        CheckConstraint(
            "check_out_at IS NULL OR check_out_at >= check_in_at",
            name="ck_event_registrations_attendance_time_order",
        ),
        Index(
            "ix_event_registrations_pending_review",
            "event_id",
            postgresql_where=text("attendance_review_required = true"),
        ),
    )


class EventSession(IdentityTimestamps, Base):
    __tablename__ = "event_sessions"

    event_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE")
    )
    session_order: Mapped[int] = mapped_column(Integer)
    session_date: Mapped[date] = mapped_column(Date())
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    service_hours: Mapped[Decimal] = mapped_column(Numeric(6, 2))

    event: Mapped[Event] = relationship(back_populates="sessions")
    attendance: Mapped[list["EventSessionAttendance"]] = relationship(
        back_populates="session",
        overlaps="registration,session_attendance",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    files: Mapped[list["EventSessionFile"]] = relationship(
        back_populates="session", cascade="all, delete-orphan", passive_deletes=True
    )

    __table_args__ = (
        UniqueConstraint("event_id", "session_date", name="uq_event_session_date"),
        UniqueConstraint("id", "event_id", name="uq_event_session_identity"),
        CheckConstraint("session_order >= 0", name="ck_event_session_order"),
        CheckConstraint("end_at > start_at", name="ck_event_session_time_order"),
        CheckConstraint("service_hours > 0", name="ck_event_session_hours_positive"),
    )


class EventSessionFile(Base):
    __tablename__ = "event_session_files"

    event_session_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("event_sessions.id", ondelete="CASCADE"), primary_key=True
    )
    file_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("files.id", ondelete="RESTRICT"), primary_key=True, index=True
    )
    uploaded_by_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    session: Mapped[EventSession] = relationship(back_populates="files")
    file: Mapped["File"] = relationship()


class EventSessionAttendance(IdentityTimestamps, Base):
    __tablename__ = "event_session_attendance"

    event_session_id: Mapped[uuid.UUID]
    event_id: Mapped[uuid.UUID]
    registration_id: Mapped[uuid.UUID] = mapped_column(index=True)
    attendance_status: Mapped[str] = mapped_column(
        String(20), default="NOT_MARKED", server_default="NOT_MARKED"
    )
    attendance_review_required: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false"), nullable=False
    )
    check_in_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    check_out_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    review_note: Mapped[str | None] = mapped_column(String(2000))

    session: Mapped[EventSession] = relationship(
        back_populates="attendance", overlaps="registration,session_attendance"
    )
    registration: Mapped[EventRegistration] = relationship(
        back_populates="session_attendance", overlaps="session,attendance"
    )
    updated_by: Mapped["User | None"] = relationship()

    __table_args__ = (
        ForeignKeyConstraint(
            ["event_session_id", "event_id"],
            ["event_sessions.id", "event_sessions.event_id"],
            name="fk_session_attendance_session_event",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["registration_id", "event_id"],
            ["event_registrations.id", "event_registrations.event_id"],
            name="fk_session_attendance_registration_event",
            ondelete="RESTRICT",
        ),
        UniqueConstraint(
            "event_session_id",
            "registration_id",
            name="uq_session_attendance_registration",
        ),
        CheckConstraint(
            "attendance_status IN ('NOT_MARKED','PRESENT','ABSENT')",
            name="ck_session_attendance_status",
        ),
        CheckConstraint(
            "check_out_at IS NULL OR check_in_at IS NOT NULL",
            name="ck_session_checkout_requires_checkin",
        ),
        CheckConstraint(
            "check_out_at IS NULL OR check_out_at >= check_in_at",
            name="ck_session_attendance_time_order",
        ),
        CheckConstraint(
            "review_note IS NULL OR length(btrim(review_note)) BETWEEN 3 AND 2000",
            name="ck_session_attendance_review_note",
        ),
    )


class EventFeedback(IdentityTimestamps, Base):
    __tablename__ = "event_feedback"

    event_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE")
    )
    volunteer_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), index=True
    )
    content: Mapped[str | None] = mapped_column(String(30000))
    overall_rating: Mapped[int | None] = mapped_column(Integer)
    organization_rating: Mapped[int | None] = mapped_column(Integer)
    relevance_rating: Mapped[int | None] = mapped_column(Integer)
    safety_rating: Mapped[int | None] = mapped_column(Integer)
    custom_answers: Mapped[dict] = mapped_column(
        JSONB, default=dict, server_default=text("'{}'::jsonb"), nullable=False
    )
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    event: Mapped[Event] = relationship()
    volunteer: Mapped["User"] = relationship()

    __table_args__ = (
        CheckConstraint(
            "content IS NULL OR length(btrim(content)) BETWEEN 1 AND 30000",
            name="ck_event_feedback_content",
        ),
        CheckConstraint(
            "overall_rating IS NULL OR overall_rating BETWEEN 1 AND 5",
            name="ck_event_feedback_overall_rating",
        ),
        CheckConstraint(
            "organization_rating IS NULL OR organization_rating BETWEEN 1 AND 5",
            name="ck_event_feedback_organization_rating",
        ),
        CheckConstraint(
            "relevance_rating IS NULL OR relevance_rating BETWEEN 1 AND 5",
            name="ck_event_feedback_relevance_rating",
        ),
        CheckConstraint(
            "safety_rating IS NULL OR safety_rating BETWEEN 1 AND 5",
            name="ck_event_feedback_safety_rating",
        ),
        UniqueConstraint(
            "event_id", "volunteer_user_id", name="uq_event_feedback_event_volunteer"
        ),
        Index("ix_event_feedback_event_submitted", "event_id", "submitted_at"),
        ForeignKeyConstraint(
            ["event_id", "volunteer_user_id"],
            ["event_registrations.event_id", "event_registrations.volunteer_user_id"],
            ondelete="CASCADE",
            name="fk_event_feedback_registration",
        ),
    )


class EventSaved(IdentityTimestamps, Base):
    __tablename__ = "event_saved_events"

    event_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE")
    )
    volunteer_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    event: Mapped[Event] = relationship()
    volunteer: Mapped["User"] = relationship()

    __table_args__ = (
        UniqueConstraint(
            "event_id", "volunteer_user_id", name="uq_event_saved_event_volunteer"
        ),
        Index("ix_event_saved_volunteer_created", "volunteer_user_id", "created_at"),
    )


class EventCertificateTemplateVersion(IdentityTimestamps, Base):
    __tablename__ = "event_certificate_template_versions"

    version: Mapped[int] = mapped_column(Integer, nullable=False)
    template_name: Mapped[str] = mapped_column(String(120), nullable=False)
    brand_label: Mapped[str] = mapped_column(String(120), nullable=False)
    certificate_title: Mapped[str] = mapped_column(String(160), nullable=False)
    intro_text: Mapped[str] = mapped_column(String(240), nullable=False)
    participation_text: Mapped[str] = mapped_column(Text, nullable=False)
    accent_color: Mapped[str] = mapped_column(String(7), nullable=False)
    orientation: Mapped[str] = mapped_column(
        String(12), nullable=False, default="LANDSCAPE", server_default="LANDSCAPE"
    )
    organization_name: Mapped[str | None] = mapped_column(String(160))
    organization_logo_data: Mapped[str | None] = mapped_column(Text)
    background_svg: Mapped[str | None] = mapped_column(Text)
    html_template: Mapped[str | None] = mapped_column(Text)
    document_template_data: Mapped[str | None] = mapped_column(Text)
    document_template_format: Mapped[str | None] = mapped_column(String(8))
    text_color: Mapped[str] = mapped_column(
        String(7), nullable=False, default="#29231F", server_default="#29231F"
    )
    font_family: Mapped[str] = mapped_column(
        String(30), nullable=False, default="SERIF", server_default="SERIF"
    )
    signature_blocks: Mapped[list[dict]] = mapped_column(
        JSONB, default=list, server_default=text("'[]'::jsonb"), nullable=False
    )
    layout_json: Mapped[dict | None] = mapped_column(JSONB)
    show_event_type: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=text("true"), nullable=False
    )
    show_event_date: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=text("true"), nullable=False
    )
    show_certificate_number: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=text("true"), nullable=False
    )
    # Schema 2 templates use a fixed design and only the simple text fields;
    # schema 1 rows are legacy designs kept so issued certificates still render.
    schema_version: Mapped[int] = mapped_column(
        Integer, default=2, server_default="1", nullable=False
    )
    kind: Mapped[str] = mapped_column(
        String(10), default="EVENT", server_default="EVENT", nullable=False
    )
    design: Mapped[str | None] = mapped_column(String(20))
    show_hours: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=text("true"), nullable=False
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false"), nullable=False
    )
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    assets: Mapped[list["EventCertificateTemplateAsset"]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True
    )

    __table_args__ = (
        UniqueConstraint("version", name="uq_event_certificate_template_version"),
        CheckConstraint("version > 0", name="ck_event_certificate_template_version"),
        CheckConstraint(
            "kind IN ('EVENT', 'BADGE')", name="ck_event_certificate_template_kind"
        ),
        CheckConstraint(
            "(schema_version = 1 AND design IS NULL) OR "
            "(schema_version = 2 AND design IN ('CLASSIC', 'MODERN', 'FRETWORK'))",
            name="ck_event_certificate_template_design",
        ),
        CheckConstraint(
            "schema_version = 2 OR NOT is_active",
            name="ck_event_certificate_template_active_schema",
        ),
        Index(
            "uq_event_certificate_template_active_kind",
            "kind",
            unique=True,
            postgresql_where=text("is_active = true"),
            sqlite_where=text("is_active = 1"),
        ),
    )


class EventCertificateTemplateAsset(Base):
    __tablename__ = "event_certificate_template_assets"

    template_version_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("event_certificate_template_versions.id", ondelete="CASCADE"),
        primary_key=True,
    )
    file_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("files.id", ondelete="RESTRICT"), primary_key=True, index=True
    )
