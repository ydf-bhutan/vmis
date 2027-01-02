import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.modules.events.schemas.limits import EVENT_CANCELLATION_REASON_WORD_LIMIT


class EventReviewInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    decision: Literal["APPROVE", "REJECT"]
    comment: str | None = Field(default=None, max_length=2000)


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
