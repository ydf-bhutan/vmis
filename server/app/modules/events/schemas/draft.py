import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationInfo,
    field_validator,
    model_validator,
)

from app.modules.announcements.services.sanitizer import sanitize_html, visible_text
from app.modules.events.schemas.feedback import EventFeedbackQuestion
from app.modules.events.schemas.limits import (
    EVENT_DESCRIPTION_WORD_LIMIT,
    EVENT_RICH_TEXT_MARKUP_LIMIT,
    EVENT_VENUE_WORD_LIMIT,
    visible_word_count,
)
from app.modules.events.schemas.session import EventSessionInput
from app.shared.text import single_line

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
        if visible_word_count(cleaned) > word_limit:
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


class EventServiceHoursInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    service_hours: Decimal = Field(gt=0, max_digits=6, decimal_places=2)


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


class EventSubmissionPolicy(BaseModel):
    restricted: bool = False
    organizations: list[EventCatalogItem] = Field(default_factory=list)
    dzongkhags: list[EventCatalogItem] = Field(default_factory=list)
    submission_mode: Literal["APPROVAL_REQUIRED", "DIRECT_PUBLISH"]
