import uuid
from datetime import datetime
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints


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
    experience_description: LongText
    lessons_learned: LongText


AuthorText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)
]


class StaffTestimonialCreate(BaseModel):
    """A story staff collected from someone without submitting it as them."""

    model_config = ConfigDict(extra="forbid")

    author_name: AuthorText
    author_role: AuthorText
    title: TrimmedTitle
    quote: LongText
    consent_confirmed: Literal[True]
    publish: bool = False


class TestimonialStatusEventRead(BaseModel):
    id: uuid.UUID
    actor_user_id: uuid.UUID | None
    actor_name: str | None
    from_status: TestimonialStatus | None
    to_status: TestimonialStatus
    created_at: datetime


class TestimonialSummary(BaseModel):
    id: uuid.UUID
    source: Literal["SUBMITTED", "ADDED"]
    submitter_user_id: uuid.UUID | None
    submitter_name: str
    submitter_email: str | None
    user_type: str
    title: str
    status: TestimonialStatus
    created_at: datetime
    updated_at: datetime
    published_at: datetime | None
    deleted_at: datetime | None


class TestimonialRead(TestimonialSummary):
    experience_description: str
    lessons_learned: str | None
    added_by_name: str | None
    consent_confirmed_at: datetime | None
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
