import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationInfo,
    field_validator,
    model_validator,
)

from app.modules.announcements.services.sanitizer import sanitize_html, visible_text


class EventDraftInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=255)
    event_type_id: uuid.UUID
    description: str | None = Field(default=None, max_length=20000)
    start_at: datetime | None = None
    end_at: datetime | None = None
    registration_closes_at: datetime | None = None
    participation_format: Literal["IN_PERSON", "VIRTUAL", "HYBRID"] = "IN_PERSON"
    venue_name: str | None = Field(default=None, max_length=4000)
    capacity: int | None = Field(default=None, ge=1, le=50000)
    min_age: int | None = Field(default=None, ge=0, le=120)
    max_age: int | None = Field(default=None, ge=0, le=120)
    allowed_gender: Literal["ALL", "FEMALE", "MALE", "OTHER"] = "ALL"
    allowance_provided: bool = False
    allowance_amount: Decimal | None = Field(
        default=None, gt=0, max_digits=10, decimal_places=2
    )
    allowance_payment_basis: Literal["FIXED_AMOUNT", "PER_DAY", "PER_HOUR"] | None = (
        None
    )
    visibility_scope: Literal["ALL_VOLUNTEERS", "RESTRICTED"] = "ALL_VOLUNTEERS"
    organization_ids: list[uuid.UUID] = Field(default_factory=list, max_length=100)
    dzongkhag_ids: list[uuid.UUID] = Field(default_factory=list, max_length=100)
    skill_ids: list[uuid.UUID] = Field(default_factory=list, max_length=50)
    focus_area_ids: list[uuid.UUID] = Field(default_factory=list, max_length=50)
    sdg_ids: list[uuid.UUID] = Field(default_factory=list, max_length=30)
    gnh_pillar_ids: list[uuid.UUID] = Field(default_factory=list, max_length=30)
    attachment_file_ids: list[uuid.UUID] = Field(default_factory=list, max_length=10)

    @field_validator("description", "venue_name")
    @classmethod
    def sanitize_rich_text(cls, value: str | None, info: ValidationInfo) -> str | None:
        if value is None:
            return None
        cleaned = sanitize_html(value)
        text = visible_text(cleaned)
        limit = 255 if info.field_name == "venue_name" else 10000
        if len(text) > limit:
            raise ValueError(f"Visible text must be {limit} characters or fewer")
        if info.field_name == "venue_name" and not text:
            return None
        return cleaned if text else None

    @model_validator(mode="after")
    def validate_dates_and_ranges(self):
        if self.start_at and self.end_at and self.end_at <= self.start_at:
            raise ValueError("Event end must be after its start")
        if (
            self.registration_closes_at
            and self.start_at
            and self.registration_closes_at > self.start_at
        ):
            raise ValueError(
                "Registration deadline must be on or before the event start"
            )
        if (
            self.min_age is not None
            and self.max_age is not None
            and self.min_age > self.max_age
        ):
            raise ValueError("Minimum age cannot exceed maximum age")
        if not self.allowance_provided and (
            self.allowance_amount is not None
            or self.allowance_payment_basis is not None
        ):
            raise ValueError("Allowance details require allowance_provided")
        if self.visibility_scope == "ALL_VOLUNTEERS" and (
            self.organization_ids or self.dzongkhag_ids
        ):
            raise ValueError("Audience selections require restricted visibility")
        for value in (self.start_at, self.end_at, self.registration_closes_at):
            if value is not None and value.utcoffset() is None:
                raise ValueError("Event dates must include a timezone")
        for name in (
            "skill_ids",
            "focus_area_ids",
            "sdg_ids",
            "gnh_pillar_ids",
            "attachment_file_ids",
            "organization_ids",
            "dzongkhag_ids",
        ):
            values = getattr(self, name)
            if len(values) != len(set(values)):
                raise ValueError(f"{name} must not contain duplicate IDs")
        return self


class EventReviewInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    decision: Literal["APPROVE", "REJECT"]
    comment: str | None = Field(default=None, max_length=2000)


class EventCancelInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    reason: str = Field(min_length=3, max_length=2000)


class EventWithdrawalInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    reason: str = Field(min_length=3, max_length=2000)


class EventCatalogItem(BaseModel):
    id: uuid.UUID
    name: str


class EventEditorOptions(BaseModel):
    event_types: list[EventCatalogItem]
    skills: list[EventCatalogItem]
    focus_areas: list[EventCatalogItem]
    sdgs: list[EventCatalogItem]
    gnh_pillars: list[EventCatalogItem]


class EventFileRead(BaseModel):
    id: uuid.UUID
    original_filename: str
    mime_type: str
    size_bytes: int | None


class EventRead(BaseModel):
    id: uuid.UUID
    title: str
    description: str | None
    event_type_id: uuid.UUID
    event_type_name: str
    created_by_user_id: uuid.UUID
    start_at: datetime | None
    end_at: datetime | None
    registration_closes_at: datetime | None
    participation_format: str
    venue_name: str | None
    capacity: int | None
    registered_count: int = 0
    participated_count: int = 0
    min_age: int | None
    max_age: int | None
    allowed_gender: str
    allowance_provided: bool
    allowance_amount: Decimal | None
    allowance_payment_basis: str | None
    visibility_scope: str
    audience_organizations: list[EventCatalogItem]
    audience_dzongkhags: list[EventCatalogItem]
    status: str
    approval_status: str
    approval_comment: str | None
    published_at: datetime | None
    completed_at: datetime | None
    cancelled_at: datetime | None
    cancellation_reason: str | None
    archived_at: datetime | None
    created_at: datetime
    updated_at: datetime
    required_skills: list[EventCatalogItem]
    focus_areas: list[EventCatalogItem]
    sdgs: list[EventCatalogItem]
    gnh_pillars: list[EventCatalogItem]
    attachments: list[EventFileRead]


class EventSummary(BaseModel):
    total: int
    open: int
    full: int
    awaiting_approval: int
    completed: int
    cancelled: int


class EventSubmissionPolicy(BaseModel):
    submission_mode: Literal["APPROVAL_REQUIRED", "DIRECT_PUBLISH"]


class EventAttendanceQrCode(BaseModel):
    payload: str
    image_data_url: str


class EventAttendanceQrs(BaseModel):
    event_id: uuid.UUID
    check_in: EventAttendanceQrCode
    check_out: EventAttendanceQrCode


class EventReportInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    event_summary: str = Field(min_length=1, max_length=100000)
    results_challenges: str = Field(min_length=1, max_length=100000)
    attachment_file_ids: list[uuid.UUID] = Field(default_factory=list, max_length=10)

    @field_validator("event_summary", "results_challenges")
    @classmethod
    def sanitize_report_text(cls, value: str) -> str:
        cleaned = sanitize_html(value)
        if len(cleaned) > 100000:
            raise ValueError("Report markup must be 100,000 characters or fewer")
        text = visible_text(cleaned)
        if not text:
            raise ValueError("Report text must contain visible text")
        if len(text) > 10000:
            raise ValueError("Report text must be 10,000 characters or fewer")
        return cleaned

    @model_validator(mode="after")
    def validate_unique_attachments(self):
        if len(self.attachment_file_ids) != len(set(self.attachment_file_ids)):
            raise ValueError("attachment_file_ids must not contain duplicate IDs")
        return self


class EventReportAttachmentRead(BaseModel):
    id: uuid.UUID
    original_filename: str
    mime_type: str
    size_bytes: int | None


class EventReportRead(BaseModel):
    id: uuid.UUID
    event_id: uuid.UUID
    submitted_by_user_id: uuid.UUID
    event_summary: str
    results_challenges: str
    submitted_at: datetime
    attachments: list[EventReportAttachmentRead]


class EventFeedbackInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    content: str = Field(min_length=1, max_length=2000)


class EventFeedbackRead(BaseModel):
    id: uuid.UUID
    event_id: uuid.UUID
    volunteer_user_id: uuid.UUID
    volunteer_name: str
    content: str
    submitted_at: datetime


class EventMyFeedbackRead(BaseModel):
    event_id: uuid.UUID
    event_title: str
    event_start_at: datetime | None
    event_end_at: datetime | None
    feedback: EventFeedbackRead | None


class EventMyParticipationRead(BaseModel):
    event_id: uuid.UUID
    event_title: str
    event_description: str | None
    event_type_name: str
    event_start_at: datetime | None
    event_end_at: datetime | None
    venue_name: str | None
    capacity: int | None
    registered_count: int
    event_status: Literal["OPEN", "FULL", "COMPLETED", "ARCHIVED"]
    attendance_status: Literal["NOT_MARKED", "PRESENT", "ABSENT"]
    check_in_at: datetime | None
    check_out_at: datetime | None
    feedback: EventFeedbackRead | None


class EventVolunteerDetailRead(EventRead):
    current_user_registration_status: Literal["REGISTERED", "CANCELLED"] | None
    current_user_audience_matches: bool
    current_user_attendance_status: Literal["NOT_MARKED", "PRESENT", "ABSENT"] | None
    current_user_withdrawn_at: datetime | None
    current_user_withdrawal_reason: str | None
    current_user_feedback: EventFeedbackRead | None


class EventOpportunityRead(BaseModel):
    id: uuid.UUID
    title: str
    description: str | None
    event_type_name: str
    start_at: datetime | None
    end_at: datetime | None
    registration_closes_at: datetime | None
    participation_format: str
    venue_name: str | None
    capacity: int | None
    registered_count: int
    current_user_registered: bool
    is_saved: bool
    audience_matches: bool
    status: Literal["OPEN", "FULL", "COMPLETED", "ARCHIVED"]
    audience_scope: Literal["ALL_VOLUNTEERS", "RESTRICTED"]


class EventRegistrationRead(BaseModel):
    id: uuid.UUID
    event_id: uuid.UUID
    volunteer_user_id: uuid.UUID
    volunteer_name: str
    email: str
    phone: str | None
    gender: str | None
    status: str
    attendance_status: str
    registered_at: datetime
    cancelled_at: datetime | None
    cancellation_reason: str | None
    check_in_at: datetime | None
    check_out_at: datetime | None


class EventRegistrationResult(BaseModel):
    id: uuid.UUID
    event_id: uuid.UUID
    status: str
    registered_at: datetime


class EventAttendanceUpdateInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    action: Literal["CHECK_IN", "CHECK_OUT", "PRESENT", "ABSENT", "NOT_MARKED"]


class EventAttendanceScanInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    qr_payload: str = Field(min_length=1, max_length=500)


class EventAttendanceScanRead(BaseModel):
    event_id: uuid.UUID
    event_title: str
    action: Literal["CHECK_IN", "CHECK_OUT"]
    attendance_status: Literal["PRESENT"]
    check_in_at: datetime | None
    check_out_at: datetime | None


class EventCertificateRead(BaseModel):
    certificate_number: str
    volunteer_name: str
    event_id: uuid.UUID
    event_title: str
    event_type_name: str
    event_start_at: datetime | None
    event_end_at: datetime | None
    issued_at: datetime
