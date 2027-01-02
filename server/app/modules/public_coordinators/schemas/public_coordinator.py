import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

ReviewStatus = Literal["DRAFT", "PENDING", "APPROVED", "CHANGES_REQUESTED", "REJECTED"]


class VersionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: int = Field(ge=0)


class ContentInput(VersionInput):
    portrait_file_id: uuid.UUID | None = None
    introduction: str = Field(max_length=300)
    quote: str | None = Field(default=None, max_length=160)

    @field_validator("introduction", "quote")
    @classmethod
    def trim(cls, value):
        return value.strip() if isinstance(value, str) else value


class ReviewInput(VersionInput):
    action: Literal["publish", "request-changes", "reject"]
    feedback: str | None = Field(default=None, max_length=2000)


class AssignmentRead(BaseModel):
    kind: Literal["ORGANIZATION", "ADMINISTRATIVE_AREA"]
    role: str
    organization: str | None = None
    dzongkhag: str | None = None


class PublicProfileRead(BaseModel):
    id: uuid.UUID
    name: str
    assignments: list[AssignmentRead]
    portrait_url: str
    introduction: str
    quote: str | None


class RevisionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    number: int
    portrait_file_id: uuid.UUID | None
    introduction: str
    quote: str | None
    status: ReviewStatus
    feedback: str | None
    created_at: datetime


class EventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    action: str
    feedback: str | None
    revision_id: uuid.UUID | None
    created_at: datetime


class ProfileSummaryRead(BaseModel):
    id: uuid.UUID
    name: str
    avatar_file_id: uuid.UUID | None = None
    assignments: list[AssignmentRead]
    version: int
    visibility: Literal["PUBLISHED", "NOT_PUBLISHED"]
    review_status: ReviewStatus


class ProfileRead(ProfileSummaryRead):
    draft: RevisionRead | None
    published: RevisionRead | None
    history: list[EventRead] = Field(default_factory=list)
