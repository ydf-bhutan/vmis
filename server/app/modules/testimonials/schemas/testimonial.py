import uuid
from datetime import datetime
from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator


class TestimonialStatus(StrEnum):
    PENDING = "PENDING"
    PUBLISHED = "PUBLISHED"
    REJECTED = "REJECTED"
    UNPUBLISHED = "UNPUBLISHED"
    WITHDRAWN = "WITHDRAWN"


TrimmedTitle = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
]
LongText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=10000)
]


class TestimonialCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: TrimmedTitle
    related_activity: str | None = Field(default=None, max_length=200)
    experience_description: LongText
    lessons_learned: LongText

    @field_validator("related_activity")
    @classmethod
    def normalize_related_activity(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip() or None


class TestimonialStatusEventRead(BaseModel):
    id: uuid.UUID
    actor_user_id: uuid.UUID | None
    actor_name: str | None
    from_status: TestimonialStatus | None
    to_status: TestimonialStatus
    created_at: datetime


class TestimonialSummary(BaseModel):
    id: uuid.UUID
    submitter_user_id: uuid.UUID
    submitter_name: str
    submitter_email: str
    user_type: str
    title: str
    related_activity: str | None
    status: TestimonialStatus
    created_at: datetime
    updated_at: datetime
    published_at: datetime | None
    deleted_at: datetime | None


class TestimonialRead(TestimonialSummary):
    experience_description: str
    lessons_learned: str
    status_changed_by_user_id: uuid.UUID | None
    status_changed_by_name: str | None
    status_changed_at: datetime | None
    status_events: list[TestimonialStatusEventRead]


class PublicTestimonialRead(BaseModel):
    """Allowlisted landing-page content, without private review or contact data."""

    id: uuid.UUID
    quote: str
    name: str
    role: str
