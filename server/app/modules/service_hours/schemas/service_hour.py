import uuid
from decimal import Decimal
from typing import Literal

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)


class ServiceHourReviewInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    decision: Literal["VERIFIED", "REJECTED"]
    note: str | None = Field(default=None, max_length=2000)

    @field_validator("note")
    @classmethod
    def normalized_note(cls, value: str | None) -> str | None:
        value = value.strip() if value else None
        return value or None

    @model_validator(mode="after")
    def rejection_requires_reason(self):
        if self.decision == "REJECTED" and (self.note is None or len(self.note) < 3):
            raise ValueError(
                "A reason of at least 3 characters is required to reject hours"
            )
        return self


class ServiceHourRecordRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    registration_id: uuid.UUID
    event_id: uuid.UUID
    volunteer_user_id: uuid.UUID
    hours: Decimal
    source: Literal["EVENT_CREDIT", "CHECK_IN_OUT", "MANUAL"]
    status: Literal["PENDING", "VERIFIED", "REJECTED"]
    submitted_at: AwareDatetime
    reviewed_at: AwareDatetime | None
    review_note: str | None
    # False when the credit is recorded but left out of the person's total.
    counts_toward_total: bool = True


class ServiceHourEntryRead(BaseModel):
    contribution_type: Literal["VOLUNTEER_PARTICIPATION"] = "VOLUNTEER_PARTICIPATION"
    event_id: uuid.UUID
    event_title: str
    event_start_at: AwareDatetime | None
    event_end_at: AwareDatetime | None
    hours: Decimal
    source: Literal["EVENT_CREDIT", "CHECK_IN_OUT", "MANUAL"]
    status: Literal["PENDING", "VERIFIED", "REJECTED"]
    submitted_at: AwareDatetime


class RecognitionBadgeRead(BaseModel):
    id: uuid.UUID
    name: str
    description: str | None
    display_order: int
    threshold_hours: Decimal
    awarded_at: AwareDatetime
    artwork_url: str | None
    celebration_pending: bool
    certificate_status: Literal["ISSUING", "ISSUED"] | None = None
    certificate_badge_name: str | None = None


class BadgeCelebrationAcknowledgedRead(BaseModel):
    award_id: uuid.UUID
    seen_at: AwareDatetime


class ServiceHourMilestoneRead(BaseModel):
    id: uuid.UUID
    name: str
    description: str | None
    display_order: int
    threshold_hours: Decimal
    progress_percent: int
    remaining_hours: Decimal
    award_method: Literal["AUTOMATIC", "MANUAL"]
    artwork_url: str | None


class ServiceHourJourneyStepRead(ServiceHourMilestoneRead):
    is_earned: bool


class MyServiceHoursRead(BaseModel):
    # False for administrators while Event Settings keeps them from earning.
    can_earn: bool
    verified_hours: Decimal
    coordinator_hours: Decimal
    combined_hours: Decimal
    pending_hours: Decimal
    badges: list[RecognitionBadgeRead]
    milestones: list[ServiceHourMilestoneRead]
    journey: list[ServiceHourJourneyStepRead]
    entries: list[ServiceHourEntryRead]
