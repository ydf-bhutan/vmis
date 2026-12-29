import re
import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    ValidationInfo,
    field_validator,
    model_validator,
)

from app.modules.announcements.services.sanitizer import sanitize_html, visible_text
from app.shared.text import single_line

EVENT_DESCRIPTION_WORD_LIMIT = 10_000
EVENT_VENUE_WORD_LIMIT = 255
EVENT_REPORT_WORD_LIMIT = 10_000
EVENT_CANCELLATION_REASON_WORD_LIMIT = 400
EVENT_RICH_TEXT_MARKUP_LIMIT = 500_000
EVENT_FEEDBACK_OPTION_CHARACTER_LIMIT = 2000
EVENT_FEEDBACK_QUESTION_CHARACTER_LIMIT = 3000
EVENT_FEEDBACK_SHORT_ANSWER_CHARACTER_LIMIT = 8000
EVENT_FEEDBACK_PARAGRAPH_CHARACTER_LIMIT = 30000
EVENT_FEEDBACK_QUESTION_WORD_LIMIT = 30
EVENT_FEEDBACK_OPTION_WORD_LIMIT = 20
EVENT_FEEDBACK_SHORT_ANSWER_WORD_LIMIT = 80
EVENT_FEEDBACK_PARAGRAPH_WORD_LIMIT = 300
EVENT_FEEDBACK_COMMENT_WORD_LIMIT = 300
CERTIFICATE_PARTICIPATION_WORD_LIMIT = 250


def _feedback_word_count(value: str) -> int:
    return len(value.split())


class EventFeedbackQuestion(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    id: uuid.UUID
    prompt: str = Field(
        min_length=1, max_length=EVENT_FEEDBACK_QUESTION_CHARACTER_LIMIT
    )
    response_type: Literal[
        "RATING",
        "YES_NO",
        "SINGLE_CHOICE",
        "MULTIPLE_CHOICE",
        "SHORT_TEXT",
        "LONG_TEXT",
    ] = "SHORT_TEXT"
    required: bool = True
    options: list[str] = Field(default_factory=list, max_length=8)
    rating_max: int = Field(default=5, ge=2, le=10)

    @field_validator("prompt")
    @classmethod
    def enforce_prompt_word_limit(cls, value: str) -> str:
        if _feedback_word_count(value) > EVENT_FEEDBACK_QUESTION_WORD_LIMIT:
            raise ValueError("Feedback questions must be 30 words or fewer")
        return value

    @field_validator("options")
    @classmethod
    def clean_options(cls, value: list[str]) -> list[str]:
        options = [option.strip() for option in value if option.strip()]
        if any(
            len(option) > EVENT_FEEDBACK_OPTION_CHARACTER_LIMIT for option in options
        ):
            raise ValueError(
                "Each feedback answer option must be 2,000 characters or fewer"
            )
        if any(
            _feedback_word_count(option) > EVENT_FEEDBACK_OPTION_WORD_LIMIT
            for option in options
        ):
            raise ValueError("Feedback answer options must be 20 words or fewer")
        if len(options) != len({option.casefold() for option in options}):
            raise ValueError("Answer options must be unique")
        return options

    @model_validator(mode="after")
    def validate_options(self):
        choice_type = self.response_type in {"SINGLE_CHOICE", "MULTIPLE_CHOICE"}
        if choice_type and not 2 <= len(self.options) <= 8:
            raise ValueError("Choice questions need between 2 and 8 options")
        if not choice_type and self.options:
            raise ValueError("Options are only supported for choice questions")
        return self


class EventFeedbackQuestionsInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    questions: list[EventFeedbackQuestion] = Field(max_length=9)

    @model_validator(mode="after")
    def unique_ids(self):
        ids = [question.id for question in self.questions]
        if len(ids) != len(set(ids)):
            raise ValueError("Feedback question IDs must be unique")
        return self


class ScheduleWindow(BaseModel):
    model_config = ConfigDict(extra="forbid")

    start_at: AwareDatetime
    end_at: AwareDatetime

    @model_validator(mode="after")
    def valid_window(self):
        if self.end_at <= self.start_at:
            raise ValueError("End time must be after start time")
        return self


class EventScheduleCheck(ScheduleWindow):
    event_id: uuid.UUID | None = None
    sessions: list[ScheduleWindow] = Field(default_factory=list, max_length=366)

    @model_validator(mode="after")
    def valid_sessions(self):
        if self.sessions and (
            self.sessions[0].start_at != self.start_at
            or self.sessions[-1].end_at != self.end_at
            or any(
                a.end_at > b.start_at for a, b in zip(self.sessions, self.sessions[1:])
            )
        ):
            raise ValueError("Sessions must match the event dates and be in order")
        return self


class EventSessionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    start_at: datetime
    end_at: datetime
    service_hours: Decimal = Field(gt=0, max_digits=6, decimal_places=2)


def _visible_word_count(value: str) -> int:
    with_block_separators = re.sub(
        r"</?(?:p|div|li|h[1-6]|ul|ol|blockquote|br)\b[^>]*>",
        " ",
        value,
        flags=re.IGNORECASE,
    )
    return len(visible_text(with_block_separators).split())


# Built-in banner artwork names; keep aligned with the client's
# features/events/lib/default-banners.ts.
EventBannerTheme = Literal[
    "ridgeline",
    "corners",
    "ribbons",
    "arcs",
    "quadrants",
    "edges",
    "rings",
    "ridgeline-dusk",
    "corners-indigo",
    "ribbons-berry",
    "arcs-berry",
    "quadrants-night",
    "edges-sky",
    "rings-indigo",
]


class EventDraftInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=255)
    event_type_id: uuid.UUID
    description: str | None = Field(
        default=None, max_length=EVENT_RICH_TEXT_MARKUP_LIMIT
    )
    start_at: datetime | None = None
    end_at: datetime | None = None
    service_hours: Decimal | None = Field(
        default=None, gt=0, max_digits=6, decimal_places=2
    )
    sessions: list[EventSessionInput] = Field(default_factory=list)
    single_overnight_session: bool = False
    registration_closes_at: datetime | None = None
    participation_format: Literal["IN_PERSON", "VIRTUAL", "HYBRID"] = "IN_PERSON"
    venue_name: str | None = Field(
        default=None, max_length=EVENT_RICH_TEXT_MARKUP_LIMIT
    )
    meeting_platform: Literal["GOOGLE_MEET", "ZOOM", "OTHER"] | None = None
    meeting_platform_name: str | None = Field(default=None, max_length=100)
    meeting_link: str | None = Field(default=None, max_length=2048)
    capacity: int | None = Field(default=None, ge=1, le=50000)
    min_age: int | None = Field(default=None, ge=0, le=120)
    max_age: int | None = Field(default=None, ge=0, le=120)
    allowed_gender: Literal[
        "ALL",
        "FEMALE",
        "MALE",
        "OTHER",
        "PREFER_NOT_TO_SAY",
    ] = "ALL"
    allowance_provided: bool = False
    allowance_amount: Decimal | None = Field(
        default=None, gt=0, max_digits=10, decimal_places=2
    )
    allowance_payment_basis: Literal["FIXED_AMOUNT", "PER_DAY", "PER_HOUR"] | None = (
        None
    )
    visibility_scope: Literal["ALL_VOLUNTEERS", "RESTRICTED"] = "ALL_VOLUNTEERS"
    audience_user_ids: list[uuid.UUID] = Field(default_factory=list, max_length=100)
    organization_ids: list[uuid.UUID] = Field(default_factory=list, max_length=100)
    dzongkhag_ids: list[uuid.UUID] = Field(default_factory=list, max_length=100)
    skill_ids: list[uuid.UUID] = Field(default_factory=list, max_length=50)
    focus_area_ids: list[uuid.UUID] = Field(default_factory=list, max_length=50)
    sdg_ids: list[uuid.UUID] = Field(default_factory=list, max_length=30)
    gnh_pillar_ids: list[uuid.UUID] = Field(default_factory=list, max_length=30)
    attachment_file_ids: list[uuid.UUID] = Field(default_factory=list, max_length=10)
    banner_file_id: uuid.UUID | None = None
    banner_theme: EventBannerTheme | None = None
    # Accept and discard this field from older clients and stored draft proposals.
    certificate_release_enabled: bool | None = Field(
        default=None, exclude=True, deprecated=True
    )
    timezone_name: str = "Asia/Thimphu"
    feedback_questions: list[EventFeedbackQuestion] = Field(
        default_factory=list,
        max_length=9,
    )

    @field_validator("title", mode="before")
    @classmethod
    def clean_title(cls, value: object) -> object:
        """Pasted tabs and line breaks would break email subjects."""
        return single_line(value) if isinstance(value, str) else value

    @field_validator("timezone_name")
    @classmethod
    def validate_timezone_name(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ValueError, ZoneInfoNotFoundError):
            raise ValueError("Choose a valid IANA time zone") from None
        return value

    @field_validator("description", "venue_name")
    @classmethod
    def sanitize_rich_text(cls, value: str | None, info: ValidationInfo) -> str | None:
        if value is None:
            return None
        cleaned = sanitize_html(value)
        text = visible_text(cleaned)
        word_limit = (
            EVENT_VENUE_WORD_LIMIT
            if info.field_name == "venue_name"
            else EVENT_DESCRIPTION_WORD_LIMIT
        )
        if _visible_word_count(cleaned) > word_limit:
            raise ValueError(f"Visible text must be {word_limit} words or fewer")
        if info.field_name == "venue_name" and not text:
            return None
        return cleaned if text else None

    @field_validator("meeting_link")
    @classmethod
    def validate_meeting_link(cls, value: str | None) -> str | None:
        if not value:
            return None
        parsed = urlsplit(value)
        if (
            parsed.scheme.lower() != "https"
            or not parsed.hostname
            or parsed.username
            or parsed.password
            or any(character.isspace() for character in value)
        ):
            raise ValueError("Enter a valid HTTPS meeting link")
        return value

    @model_validator(mode="after")
    def validate_dates_and_ranges(self):
        if self.participation_format == "IN_PERSON":
            self.meeting_platform = None
            self.meeting_platform_name = None
            self.meeting_link = None
        elif self.meeting_platform != "OTHER":
            self.meeting_platform_name = None
        elif self.meeting_platform_name is not None:
            self.meeting_platform_name = self.meeting_platform_name.strip() or None
        timezone = ZoneInfo(self.timezone_name)
        for value in (self.start_at, self.end_at, self.registration_closes_at):
            if value is None:
                continue
            if value.utcoffset() is None:
                raise ValueError("Event dates must include a timezone")
            if value.utcoffset() != value.astimezone(timezone).utcoffset():
                raise ValueError(
                    "Event schedule times must use the selected event time zone"
                )
        spans_local_dates = bool(
            self.start_at
            and self.end_at
            and self.start_at.astimezone(timezone).date()
            != self.end_at.astimezone(timezone).date()
        )
        if self.single_overnight_session and not spans_local_dates:
            raise ValueError("A single overnight session must span more than one date")
        if self.single_overnight_session and self.sessions:
            raise ValueError("Choose either one overnight session or daily sessions")
        if (
            spans_local_dates
            and not self.single_overnight_session
            and not self.sessions
        ):
            raise ValueError("Add at least one session for this date range")
        if self.sessions:
            local_sessions = []
            for session in self.sessions:
                for value in (session.start_at, session.end_at):
                    if value.utcoffset() is None:
                        raise ValueError("Session times must include a time zone")
                    if value.utcoffset() != value.astimezone(timezone).utcoffset():
                        raise ValueError(
                            "Session times must use the selected event time zone"
                        )
                local_start = session.start_at.astimezone(timezone)
                local_end = session.end_at.astimezone(timezone)
                if local_start.date() != local_end.date():
                    raise ValueError("Each daily session must start and end on one day")
                duration = Decimal(
                    str((session.end_at - session.start_at).total_seconds())
                ) / Decimal(3600)
                if session.end_at <= session.start_at:
                    raise ValueError("Each session must end after it starts")
                if session.service_hours > duration:
                    raise ValueError(
                        "Credited hours cannot exceed that day's scheduled duration"
                    )
                local_sessions.append((local_start.date(), session))
            dates = [session_date for session_date, _ in local_sessions]
            if dates != sorted(set(dates)):
                raise ValueError("Sessions must use unique dates in date order")
            if not self.start_at or not self.end_at:
                raise ValueError("Set the event start and end before adding sessions")
            if (
                local_sessions[0][1].start_at != self.start_at
                or local_sessions[-1][1].end_at != self.end_at
            ):
                raise ValueError(
                    "The event start and end must match its first and last session"
                )
            self.service_hours = sum(
                (session.service_hours for session in self.sessions), Decimal(0)
            )
        if self.start_at and self.end_at and self.end_at <= self.start_at:
            raise ValueError("Event end must be after its start")
        if self.service_hours is not None and self.start_at and self.end_at:
            scheduled_hours = Decimal(
                str((self.end_at - self.start_at).total_seconds())
            ) / Decimal(3600)
            if self.service_hours > scheduled_hours:
                raise ValueError(
                    "Credited service hours cannot exceed the scheduled event duration"
                )
        if (
            self.registration_closes_at
            and self.start_at
            and self.registration_closes_at > self.start_at
        ):
            raise ValueError("Registration deadline cannot be after the event starts")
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
        question_ids = [question.id for question in self.feedback_questions]
        if len(question_ids) != len(set(question_ids)):
            raise ValueError("Feedback question IDs must be unique")
        return self


class EventDraftCreateInput(EventDraftInput):
    draft_id: uuid.UUID | None = None


class EventReviewInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    decision: Literal["APPROVE", "REJECT"]
    comment: str | None = Field(default=None, max_length=2000)


class EventServiceHoursInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    service_hours: Decimal = Field(gt=0, max_digits=6, decimal_places=2)


class EventChangeReviewInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    request_id: uuid.UUID
    decision: Literal["APPROVE", "REJECT"]
    comment: str | None = Field(default=None, max_length=2000)


class EventChangeFieldRead(BaseModel):
    label: str
    current_value: str
    proposed_value: str


class EventChangeRequestRead(BaseModel):
    request_id: uuid.UUID
    event_id: uuid.UUID
    submitted_by_user_id: uuid.UUID
    submitted_at: datetime
    fields: list[EventChangeFieldRead]


class EventCancelInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    reason: str = Field(min_length=3, max_length=25_000)

    @field_validator("reason")
    @classmethod
    def validate_reason_word_limit(cls, value: str) -> str:
        if len(value.split()) > EVENT_CANCELLATION_REASON_WORD_LIMIT:
            raise ValueError(
                f"Cancellation reason must be {EVENT_CANCELLATION_REASON_WORD_LIMIT} words or fewer"
            )
        return value


class EventWithdrawalInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    reason: str | None = Field(default=None, min_length=3, max_length=2000)


class EventCatalogItem(BaseModel):
    id: uuid.UUID
    name: str
    logo_file_id: uuid.UUID | None = None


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


class PublicEventSummary(BaseModel):
    id: uuid.UUID
    title: str
    event_type_name: str
    start_at: datetime
    end_at: datetime
    timezone_name: str
    participation_format: Literal["IN_PERSON", "VIRTUAL", "HYBRID"]
    registration_closes_at: datetime
    banner_url: str | None = None
    banner_theme: str | None = None


class PublicEventDetail(PublicEventSummary):
    description: str | None
    venue_name: str | None
    min_age: int | None
    max_age: int | None
    registration_open: bool


class EventRead(BaseModel):
    can_co_manage: bool = False
    has_protected_history: bool | None = None
    id: uuid.UUID
    title: str
    description: str | None
    event_type_id: uuid.UUID
    event_type_name: str
    created_by_user_id: uuid.UUID
    start_at: datetime | None
    end_at: datetime | None
    service_hours: Decimal | None = None
    sessions: list["EventSessionRead"] = Field(default_factory=list)
    registration_closes_at: datetime | None
    participation_format: str
    venue_name: str | None
    meeting_platform: str | None = None
    meeting_platform_name: str | None = None
    meeting_link: str | None = None
    capacity: int | None
    registered_count: int = 0
    withdrawn_count: int = 0
    participated_count: int = 0
    absent_count: int = 0
    attendance_review_count: int = 0
    creator_credit_eligible: bool | None = None
    female_count: int = 0
    male_count: int = 0
    other_count: int = 0
    unspecified_gender_count: int = 0
    present_female_count: int = 0
    present_male_count: int = 0
    present_other_count: int = 0
    present_unspecified_gender_count: int = 0
    min_age: int | None
    max_age: int | None
    allowed_gender: str
    allowance_provided: bool
    allowance_amount: Decimal | None
    allowance_payment_basis: str | None
    visibility_scope: str
    audience_users: list[EventCatalogItem] = Field(default_factory=list)
    audience_organizations: list[EventCatalogItem]
    audience_dzongkhags: list[EventCatalogItem]
    status: str
    approval_status: str
    approval_comment: str | None
    change_request_pending: bool = False
    registration_scheduled_closes_at: datetime | None = None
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
    banner_image: EventFileRead | None
    banner_theme: str | None = None
    timezone_name: str
    feedback_questions: list[EventFeedbackQuestion] = Field(default_factory=list)
    feedback_questions_locked: bool = False


class EventSummary(BaseModel):
    total: int
    open: int
    full: int
    awaiting_approval: int
    completed: int
    cancelled: int
    attendance_to_review: int


class EventSubmissionPolicy(BaseModel):
    restricted: bool = False
    organizations: list[EventCatalogItem] = Field(default_factory=list)
    dzongkhags: list[EventCatalogItem] = Field(default_factory=list)
    submission_mode: Literal["APPROVAL_REQUIRED", "DIRECT_PUBLISH"]


class EventSessionRead(BaseModel):
    id: uuid.UUID
    session_order: int
    session_date: date
    start_at: datetime
    end_at: datetime
    service_hours: Decimal


class EventSessionAttachmentInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    file_id: uuid.UUID


class EventSessionAttachmentRead(BaseModel):
    file_id: uuid.UUID
    original_filename: str
    mime_type: str
    size_bytes: int
    uploaded_at: datetime


class EventAttendanceQrCode(BaseModel):
    payload: str
    image_data_url: str
    pdf_data_url: str


class EventAttendanceQrs(BaseModel):
    event_id: uuid.UUID
    check_in: EventAttendanceQrCode
    check_out: EventAttendanceQrCode
    sessions: list["EventSessionQrCodes"] = Field(default_factory=list)


class EventSessionQrCodes(BaseModel):
    session_id: uuid.UUID
    session_date: date
    check_in: EventAttendanceQrCode
    check_out: EventAttendanceQrCode


class EventReportInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    event_summary: str = Field(default="", max_length=EVENT_RICH_TEXT_MARKUP_LIMIT)
    results_challenges: str = Field(default="", max_length=EVENT_RICH_TEXT_MARKUP_LIMIT)
    workflow_action: Literal["SAVE_DRAFT", "SUBMIT"] = "SUBMIT"
    activity_partners: str = Field(default="", max_length=EVENT_RICH_TEXT_MARKUP_LIMIT)
    activity_key_outcomes: str = Field(
        default="", max_length=EVENT_RICH_TEXT_MARKUP_LIMIT
    )
    initiative_name: str = Field(default="", max_length=EVENT_RICH_TEXT_MARKUP_LIMIT)
    initiative_objective: str = Field(
        default="", max_length=EVENT_RICH_TEXT_MARKUP_LIMIT
    )
    initiative_outcome: str = Field(default="", max_length=EVENT_RICH_TEXT_MARKUP_LIMIT)
    initiative_value_addition: str = Field(
        default="", max_length=EVENT_RICH_TEXT_MARKUP_LIMIT
    )
    initiative_status: Literal["", "PLANNED", "ONGOING", "COMPLETED"] = ""
    initiative_ydf_alignment: str = Field(
        default="", max_length=EVENT_RICH_TEXT_MARKUP_LIMIT
    )
    challenges_risks: str = Field(default="", max_length=EVENT_RICH_TEXT_MARKUP_LIMIT)
    opportunities: str = Field(default="", max_length=EVENT_RICH_TEXT_MARKUP_LIMIT)
    upcoming_plans: str = Field(default="", max_length=EVENT_RICH_TEXT_MARKUP_LIMIT)
    testimonials: str = Field(default="", max_length=EVENT_RICH_TEXT_MARKUP_LIMIT)
    media_links: str = Field(default="", max_length=EVENT_RICH_TEXT_MARKUP_LIMIT)
    funds_raised: Decimal = Field(
        default=Decimal("0.00"), ge=0, max_digits=14, decimal_places=2
    )
    funds_received: Decimal = Field(
        default=Decimal("0.00"), ge=0, max_digits=14, decimal_places=2
    )
    expenditure: Decimal = Field(
        default=Decimal("0.00"), ge=0, max_digits=14, decimal_places=2
    )
    attachment_file_ids: list[uuid.UUID] = Field(default_factory=list, max_length=10)

    @field_validator(
        "event_summary",
        "results_challenges",
        "activity_partners",
        "activity_key_outcomes",
        "initiative_name",
        "initiative_objective",
        "initiative_outcome",
        "initiative_value_addition",
        "initiative_ydf_alignment",
        "challenges_risks",
        "opportunities",
        "upcoming_plans",
        "testimonials",
        "media_links",
    )
    @classmethod
    def sanitize_report_text(cls, value: str) -> str:
        cleaned = sanitize_html(value)
        if len(cleaned) > EVENT_RICH_TEXT_MARKUP_LIMIT:
            raise ValueError("Report formatting is too long")
        if not visible_text(cleaned):
            return ""
        if _visible_word_count(cleaned) > EVENT_REPORT_WORD_LIMIT:
            raise ValueError(
                f"Report text must be {EVENT_REPORT_WORD_LIMIT:,} words or fewer"
            )
        return cleaned

    @model_validator(mode="after")
    def validate_unique_attachments(self):
        if self.workflow_action == "SUBMIT" and (
            not visible_text(self.event_summary)
            or not visible_text(self.results_challenges)
        ):
            raise ValueError("Enter the event summary and results or challenges")
        if len(self.attachment_file_ids) != len(set(self.attachment_file_ids)):
            raise ValueError("attachment_file_ids must not contain duplicate IDs")
        return self


class EventReportAttachmentRead(BaseModel):
    id: uuid.UUID
    original_filename: str
    mime_type: str
    size_bytes: int | None


class EventReportRevisionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["WITHDRAW"]
    submitted_at: datetime


class EventReportChange(BaseModel):
    field: str
    previous: str
    updated: str


class EventReportActivity(BaseModel):
    action: Literal["submit", "resubmit", "return"]
    reason: str | None = None
    changes: list[EventReportChange] | None = None
    occurred_at: datetime
    actor_name: str | None
    actor_email: str | None


class EventReportRead(BaseModel):
    can_return: bool = False
    activity: list[EventReportActivity] = Field(default_factory=list)
    last_edited_at: datetime | None = None
    resubmitted_at: datetime | None = None
    revision_action: Literal["WITHDRAW"] | None = None
    is_revision: bool = False
    id: uuid.UUID
    event_id: uuid.UUID
    submitted_by_user_id: uuid.UUID
    event_summary: str
    results_challenges: str
    activity_partners: str
    activity_key_outcomes: str
    initiative_name: str
    initiative_objective: str
    initiative_outcome: str
    initiative_value_addition: str
    initiative_status: str
    initiative_ydf_alignment: str
    challenges_risks: str
    opportunities: str
    upcoming_plans: str
    testimonials: str
    media_links: str
    funds_raised: Decimal
    funds_received: Decimal
    expenditure: Decimal
    balance: Decimal
    submitted_at: datetime
    status: Literal["DRAFT", "SUBMITTED", "RETURNED", "APPROVED"]
    workflow_stage: str
    review_comment: str | None
    attachments: list[EventReportAttachmentRead]


class EventReportSummary(BaseModel):
    total: int
    not_submitted: int
    draft: int
    submitted: int
    returned: int


class EventReportListRead(BaseModel):
    can_edit: bool
    can_open: bool
    can_return: bool = False
    report_id: uuid.UUID | None
    event_id: uuid.UUID
    event_title: str
    event_type_name: str
    event_start_at: datetime | None
    event_end_at: datetime | None
    timezone_name: str
    event_status: str
    report_status: str
    location: str | None
    review_comment: str | None
    submitted_by_user_id: uuid.UUID | None
    submitted_by_name: str | None
    submitted_at: datetime | None


class EventFeedbackInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    overall_rating: int | None = Field(default=None, ge=1, le=5)
    organization_rating: int | None = Field(default=None, ge=1, le=5)
    relevance_rating: int | None = Field(default=None, ge=1, le=5)
    safety_rating: int | None = Field(default=None, ge=1, le=5)
    content: str | None = Field(
        default=None, max_length=EVENT_FEEDBACK_PARAGRAPH_CHARACTER_LIMIT
    )
    custom_answers: dict[str, Any] = Field(default_factory=dict, max_length=9)

    @field_validator("content")
    @classmethod
    def blank_content_is_optional(cls, value: str | None) -> str | None:
        if not value:
            return None
        if _feedback_word_count(value) > EVENT_FEEDBACK_COMMENT_WORD_LIMIT:
            raise ValueError("Additional comments must be 300 words or fewer")
        return value


class EventFeedbackRead(BaseModel):
    id: uuid.UUID
    event_id: uuid.UUID
    volunteer_user_id: uuid.UUID
    volunteer_name: str
    content: str | None
    overall_rating: int | None
    organization_rating: int | None
    relevance_rating: int | None
    safety_rating: int | None
    custom_answers: dict[str, Any] = Field(default_factory=dict)
    submitted_at: datetime


class EventFeedbackAnswerRead(BaseModel):
    id: uuid.UUID
    answer: str
    submitted_at: datetime


class EventFeedbackRatingSummary(BaseModel):
    average: float | None
    distribution: list[int] = Field(min_length=2, max_length=10)


class EventFeedbackQuestionSummary(BaseModel):
    answered_count: int
    option_counts: dict[str, int] = Field(default_factory=dict)
    text_answers: list[str] = Field(default_factory=list, max_length=100)


class EventFeedbackSummary(BaseModel):
    total_responses: int
    ratings: dict[str, EventFeedbackRatingSummary] = Field(default_factory=dict)
    questions: dict[str, EventFeedbackQuestionSummary] = Field(default_factory=dict)


class EventMyFeedbackRead(BaseModel):
    event_id: uuid.UUID
    event_title: str
    event_start_at: datetime | None
    event_end_at: datetime | None
    timezone_name: str
    feedback: EventFeedbackRead | None


class EventMyParticipationRead(BaseModel):
    event_id: uuid.UUID
    registration_status: Literal["REGISTERED", "WAITLISTED"]
    event_title: str
    event_description: str | None
    event_type_name: str
    event_start_at: datetime | None
    event_end_at: datetime | None
    timezone_name: str
    venue_name: str | None
    capacity: int | None
    registered_count: int
    event_status: Literal["OPEN", "FULL", "COMPLETED", "ARCHIVED"]
    banner_image: EventFileRead | None = None
    banner_theme: str | None = None
    attendance_status: Literal["NOT_MARKED", "PRESENT", "ABSENT"]
    attendance_review_required: bool
    check_in_at: datetime | None
    check_out_at: datetime | None
    feedback: EventFeedbackRead | None


class EventMyParticipationSummaryRead(BaseModel):
    upcoming_events: int
    attendance_days_awaiting_confirmation: int


class EventVolunteerDetailRead(EventRead):
    participant_avatar_urls: list[str] = Field(default_factory=list)
    current_user_registration_status: (
        Literal["REGISTERED", "WAITLISTED", "CANCELLED"] | None
    )
    current_user_waitlist_position: int | None = None
    current_user_audience_matches: bool
    # The creator and assigned coordinators run the event and cannot register.
    current_user_on_event_team: bool = False
    current_user_attendance_status: Literal["NOT_MARKED", "PRESENT", "ABSENT"] | None
    current_user_attendance_review_required: bool
    current_user_has_certificate: bool = False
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
    current_user_waitlisted: bool
    is_saved: bool
    audience_matches: bool
    status: Literal["OPEN", "FULL", "COMPLETED", "ARCHIVED"]
    audience_scope: Literal["ALL_VOLUNTEERS", "RESTRICTED"]
    banner_image: EventFileRead | None = None
    banner_theme: str | None = None
    timezone_name: str


class EventRegistrationRead(BaseModel):
    id: uuid.UUID
    event_id: uuid.UUID
    volunteer_user_id: uuid.UUID
    volunteer_name: str
    email: str
    phone: str | None
    gender: str | None
    avatar_file_id: uuid.UUID | None = None
    avatar_url: str | None = None
    status: Literal["REGISTERED", "WAITLISTED", "CANCELLED"]
    participation_basis: Literal["VOLUNTEER", "STAFF"] = "VOLUNTEER"
    attendance_status: str
    attendance_review_required: bool
    registered_at: datetime
    waitlisted_at: datetime | None = None
    cancelled_at: datetime | None
    cancellation_reason: str | None
    check_in_at: datetime | None
    check_out_at: datetime | None
    session_attendance: list["EventSessionAttendanceRead"] = Field(default_factory=list)


class EventSessionAttendanceRead(BaseModel):
    session_id: uuid.UUID
    session_date: date
    session_order: int
    service_hours: Decimal
    attendance_status: str
    attendance_review_required: bool
    check_in_at: datetime | None
    check_out_at: datetime | None
    updated_by_user_id: uuid.UUID | None
    review_note: str | None


class EventSessionAttendanceSummaryRead(BaseModel):
    session_id: uuid.UUID
    registered_count: int
    present_count: int
    absent_count: int
    not_marked_count: int
    review_count: int


class EventRegistrationResult(BaseModel):
    id: uuid.UUID
    event_id: uuid.UUID
    status: Literal["REGISTERED", "WAITLISTED"]
    registered_at: datetime


class WaitlistCapacityIncrease(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_capacity: int = Field(ge=1, le=50000)
    expected_registered: int = Field(ge=0, le=50000)


class EventWaitlistPromotionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    count: int = Field(ge=1, le=100)
    first_id: uuid.UUID
    expected_total: int = Field(ge=1)
    increase_capacity: WaitlistCapacityIncrease | None = None


class EventWaitlistPromotionRead(BaseModel):
    promoted_count: int
    next_id: uuid.UUID | None
    capacity: int | None


class EventAttendanceUpdateInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    action: Literal["CHECK_IN", "CHECK_OUT", "PRESENT", "ABSENT", "NOT_MARKED"]
    session_id: uuid.UUID | None = None
    note: str | None = Field(default=None, min_length=3, max_length=2000)


class EventBulkAttendanceInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    registration_ids: list[uuid.UUID] = Field(min_length=1, max_length=100)
    action: Literal["PRESENT", "ABSENT"]
    session_id: uuid.UUID | None = None


class EventBulkAttendanceRead(BaseModel):
    action: Literal["PRESENT", "ABSENT"]
    updated_count: int
    updated_ids: list[uuid.UUID]


class EventAttendanceScanInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    qr_payload: str = Field(min_length=1, max_length=500)


class EventAttendanceScanRead(BaseModel):
    event_id: uuid.UUID
    event_title: str
    action: Literal["CHECK_IN", "CHECK_OUT"]
    attendance_status: Literal["NOT_MARKED", "PRESENT", "ABSENT"]
    attendance_review_required: bool
    check_in_at: datetime | None
    check_out_at: datetime | None
    session_id: uuid.UUID | None = None
    session_date: date | None = None


class EventAttendanceStatusRead(BaseModel):
    event_id: uuid.UUID
    event_title: str
    attendance_status: Literal["NOT_MARKED", "PRESENT", "ABSENT"]
    attendance_review_required: bool
    check_in_at: datetime | None
    check_out_at: datetime | None
    session_id: uuid.UUID | None = None
    session_date: date | None = None


class CertificateLayoutElement(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    id: str = Field(min_length=1, max_length=80, pattern=r"^[A-Za-z0-9_-]+$")
    type: Literal["dynamic_text", "static_text", "image"]
    field: (
        Literal[
            "participant_name",
            "volunteer_cid",
            "event_name",
            "event_date",
            "event_type",
            "certificate_number",
            "organization_name",
            "signer_name",
            "signer_title",
            "issue_date",
        ]
        | None
    ) = None
    text: str | None = Field(default=None, max_length=500)
    file_id: uuid.UUID | None = None
    x: float = Field(ge=0, le=1)
    y: float = Field(ge=0, le=1)
    width: float = Field(gt=0, le=1)
    height: float = Field(gt=0, le=1)
    font_family: Literal["SERIF", "SANS", "CLASSIC"] = "SERIF"
    font_size: int = Field(default=28, ge=8, le=120)
    font_weight: Literal["normal", "bold"] = "normal"
    color: str = Field(default="#29231F", pattern=r"^#[0-9A-Fa-f]{6}$")
    alignment: Literal["left", "center", "right"] = "center"
    rotation: int = Field(default=0, ge=-180, le=180)
    z_index: int = Field(default=0, ge=0, le=100)

    @model_validator(mode="after")
    def validate_content(self):
        if self.type == "dynamic_text" and self.field is None:
            raise ValueError("Dynamic text must use an allowed certificate field")
        if self.type == "static_text" and not (self.text or "").strip():
            raise ValueError("Static text elements cannot be empty")
        if self.type == "image" and self.file_id is None:
            raise ValueError("Image elements must reference a private uploaded file")
        if self.type != "image" and self.file_id is not None:
            raise ValueError("Only image elements can reference uploaded files")
        return self


class CertificateVisualLayout(BaseModel):
    model_config = ConfigDict(extra="forbid")

    orientation: Literal["LANDSCAPE", "PORTRAIT"]
    canvas_width: Literal[842] = 842
    canvas_height: Literal[595, 1191] = 595
    elements: list[CertificateLayoutElement] = Field(min_length=1, max_length=40)

    @model_validator(mode="after")
    def validate_page_orientation(self):
        expected = 595 if self.orientation == "LANDSCAPE" else 1191
        if self.canvas_height != expected:
            raise ValueError("Canvas dimensions must match the selected A4 orientation")
        if len({element.id for element in self.elements}) != len(self.elements):
            raise ValueError("Layout element IDs must be unique")
        if any(
            element.x + element.width > 1.001 or element.y + element.height > 1.001
            for element in self.elements
        ):
            raise ValueError("Layout elements must fit within the certificate page")
        return self


class EventCertificateRead(BaseModel):
    certificate_number: str
    volunteer_name: str
    volunteer_cid: str | None = None
    volunteer_hours: Decimal = Decimal(0)
    event_id: uuid.UUID | None = None
    event_title: str = ""
    event_type_name: str = ""
    event_start_at: datetime | None = None
    event_end_at: datetime | None = None
    badge_name: str | None = None
    timezone_name: str
    issued_at: datetime
    template_name: str = "VMIS participation"
    brand_label: str = "VMIS · VOLUNTEER PARTICIPATION"
    certificate_title: str = "Certificate of Participation"
    intro_text: str = "This certifies that"
    participation_text: str = "participated in"
    accent_color: str = "#F58220"
    orientation: Literal["LANDSCAPE", "PORTRAIT"] = "LANDSCAPE"
    organization_name: str | None = None
    organization_logo_data: str | None = None
    background_svg: str | None = None
    html_template: str | None = Field(default=None, exclude=True)
    document_template_data: str | None = Field(default=None, exclude=True)
    document_template_format: Literal["DOCX"] | None = None
    text_color: str = "#29231F"
    font_family: Literal["SERIF", "SANS", "CLASSIC"] = "SERIF"
    signature_blocks: list[dict[str, str]] = Field(default_factory=list)
    show_event_type: bool = True
    show_event_date: bool = True
    show_certificate_number: bool = True
    layout_json: CertificateVisualLayout | None = None
    preview_html: str = ""
    verification_url: str | None = None


class CertificateSignatoryInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=80)
    title: str = Field(default="", max_length=80)
    # A private PNG/JPEG uploaded for this template; optional.
    file_id: uuid.UUID | None = None


class EventCertificateTemplateInput(BaseModel):
    """The few choices an administrator makes; layout and branding are fixed."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    kind: Literal["EVENT", "BADGE"]
    template_name: str = Field(min_length=2, max_length=120)
    design: Literal["CLASSIC", "MODERN", "FRETWORK"]
    title: str = Field(min_length=3, max_length=60)
    statement: str = Field(min_length=3, max_length=200)
    show_event_date: bool = True
    show_event_type: bool = True
    show_hours: bool = True
    signatories: list[CertificateSignatoryInput] = Field(
        default_factory=list, max_length=2
    )

    @field_validator("title", "statement", "template_name")
    @classmethod
    def single_line(cls, value: str) -> str:
        text = " ".join(value.split())
        if not text:
            raise ValueError("Enter some text")
        if "{{" in text or "}}" in text:
            raise ValueError(
                "Remove {{ }} placeholders. The volunteer's name, the event and "
                "the details are added to the certificate automatically."
            )
        return text

    @model_validator(mode="after")
    def distinct_images(self):
        images = [item.file_id for item in self.signatories if item.file_id]
        if len(images) != len(set(images)):
            raise ValueError("Use a different signature image for each signatory")
        return self


class CertificateSignatoryRead(BaseModel):
    name: str
    title: str = ""
    file_id: uuid.UUID | None = None


class EventCertificateTemplateRead(BaseModel):
    """A template version summary. Legacy versions are listed read-only."""

    id: uuid.UUID
    version: int
    kind: Literal["EVENT", "BADGE"]
    template_name: str
    design: Literal["CLASSIC", "MODERN", "FRETWORK"] | None
    title: str
    statement: str
    show_event_date: bool
    show_event_type: bool
    show_hours: bool
    signatories: list[CertificateSignatoryRead]
    is_legacy: bool
    is_active: bool
    is_in_use: bool = False
    created_at: datetime


class CertificatePreviewRead(BaseModel):
    html: str


class CertificateSignatoryPublic(BaseModel):
    name: str
    title: str = ""


class CertificateSummaryRead(BaseModel):
    certificate_code: str
    kind: Literal["EVENT", "BADGE"]
    recipient_name: str
    title: str
    event_title: str | None = None
    badge_name: str | None = None
    event_start: datetime | None = None
    event_end: datetime | None = None
    timezone_name: str = "Asia/Thimphu"
    verified_hours: Decimal | None = None
    issuer: str
    signatories: list[CertificateSignatoryPublic] = Field(default_factory=list)
    issued_at: datetime


class MyCertificateRead(CertificateSummaryRead):
    verification_url: str


class OwnedCertificateRead(BaseModel):
    id: uuid.UUID
    certificate_code: str
    kind: Literal["EVENT", "BADGE"]
    title: str
    event_title: str | None
    badge_name: str | None
    issued_at: datetime


class PublicCertificateVerificationRead(CertificateSummaryRead):
    status: Literal["VALID", "REVOKED", "INVALID"]
    signature_valid: bool
    revoked_at: datetime | None = None
    pdf_sha256: str | None = None
    signature_algorithm: str
    key_fingerprint: str
    checked_at: datetime


class IssuedCertificateRead(CertificateSummaryRead):
    id: uuid.UUID
    status: Literal["ISSUED", "REVOKED"]
    revoked_at: datetime | None = None
    pdf_ready: bool


class CertificateRevocationInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    reason: str = Field(min_length=3, max_length=2000)


class CertificateCidCheckInput(BaseModel):
    cid: str = Field(min_length=7, max_length=20, pattern=r"^[0-9]+$")


class CertificateCidCheckRead(BaseModel):
    matches: bool
