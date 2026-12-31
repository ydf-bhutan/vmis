import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.modules.events.schemas.event import EventFileRead, EventRead
from app.modules.events.schemas.feedback import EventFeedbackRead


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
