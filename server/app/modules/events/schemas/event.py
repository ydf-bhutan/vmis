import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

from app.modules.events.schemas.draft import EventCatalogItem
from app.modules.events.schemas.feedback import EventFeedbackQuestion
from app.modules.events.schemas.session import EventSessionRead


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
    sessions: list[EventSessionRead] = Field(default_factory=list)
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
    # False when the creator is an administrator who does not earn hours.
    creator_earns_hours: bool | None = None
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
