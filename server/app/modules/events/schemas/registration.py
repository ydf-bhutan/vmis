import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.modules.events.schemas.attendance import EventSessionAttendanceRead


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
    session_attendance: list[EventSessionAttendanceRead] = Field(default_factory=list)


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
