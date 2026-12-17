import uuid
from datetime import datetime
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator


class AnnouncementStatus(StrEnum):
    DRAFT = "DRAFT"
    SCHEDULED = "SCHEDULED"
    PUBLISHED = "PUBLISHED"
    ARCHIVED = "ARCHIVED"


class PublishMethod(StrEnum):
    NOW = "NOW"
    SCHEDULED = "SCHEDULED"


TrimmedTitle = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]


class AudienceInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    target_all: bool = True
    role_ids: list[uuid.UUID] = Field(default_factory=list, max_length=50)
    location_ids: list[uuid.UUID] = Field(default_factory=list, max_length=50)
    organization_ids: list[uuid.UUID] = Field(default_factory=list, max_length=100)

    @field_validator("role_ids", "location_ids", "organization_ids")
    @classmethod
    def unique_ids(cls, value: list[uuid.UUID]) -> list[uuid.UUID]:
        if len(value) != len(set(value)):
            raise ValueError("Audience selections must not contain duplicates")
        return value


MAX_ATTACHMENTS = 20


class ContentInput(AudienceInput):
    """Fields the create and edit forms share."""

    is_pinned: bool = False
    pinned_until: datetime | None = None
    attachment_file_ids: list[uuid.UUID] = Field(
        default_factory=list, max_length=MAX_ATTACHMENTS
    )

    @field_validator("attachment_file_ids")
    @classmethod
    def unique_attachments(cls, value: list[uuid.UUID]) -> list[uuid.UUID]:
        if len(value) != len(set(value)):
            raise ValueError("Attachments must not contain duplicates")
        return value

    @field_validator("pinned_until")
    @classmethod
    def aware_pin(cls, value: datetime | None) -> datetime | None:
        if value is not None and value.tzinfo is None:
            raise ValueError("Pin end time must include a timezone")
        return value


class AnnouncementCreate(ContentInput):
    title: TrimmedTitle = ""
    content: str = Field(default="", max_length=100_000)
    action: Literal["DRAFT", "PUBLISH_NOW", "SCHEDULE"] = "DRAFT"
    scheduled_at: datetime | None = None

    @field_validator("scheduled_at")
    @classmethod
    def aware_schedule(cls, value: datetime | None) -> datetime | None:
        if value is not None and value.tzinfo is None:
            raise ValueError("Scheduled time must include a timezone")
        return value


class AnnouncementUpdate(ContentInput):
    """Replaces the editable fields. ``attachment_file_ids`` are new uploads."""

    title: TrimmedTitle
    content: str = Field(max_length=100_000)
    remove_attachment_ids: list[uuid.UUID] = Field(
        default_factory=list, max_length=MAX_ATTACHMENTS
    )
    expected_updated_at: datetime | None = None

    @field_validator("expected_updated_at")
    @classmethod
    def aware_version(cls, value: datetime | None) -> datetime | None:
        if value is not None and value.tzinfo is None:
            raise ValueError("Updated time must include a timezone")
        return value


class ScheduleInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scheduled_at: datetime

    @field_validator("scheduled_at")
    @classmethod
    def aware_schedule(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            raise ValueError("Scheduled time must include a timezone")
        return value


class AttachmentInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    file_id: uuid.UUID


class AudienceReference(BaseModel):
    id: uuid.UUID
    code: str | None = None
    name: str


class AttachmentRead(BaseModel):
    id: uuid.UUID
    file_id: uuid.UUID
    file_name: str
    file_size: int
    mime_type: str
    created_at: datetime


class AnnouncementRead(BaseModel):
    id: uuid.UUID
    title: str
    content: str
    status: AnnouncementStatus
    publish_method: PublishMethod | None
    target_all: bool | None
    audience_label: str | None
    roles: list[AudienceReference] = Field(default_factory=list)
    locations: list[AudienceReference] = Field(default_factory=list)
    organizations: list[AudienceReference] = Field(default_factory=list)
    attachments: list[AttachmentRead]
    scheduled_at: datetime | None
    published_at: datetime | None
    archived_at: datetime | None
    created_at: datetime
    updated_at: datetime
    edited_at: datetime | None
    is_pinned: bool = False
    pinned_until: datetime | None = None
    is_unread: bool = False
    read_at: datetime | None = None
    read_count: int | None = None


class AnnouncementSummary(BaseModel):
    id: uuid.UUID
    title: str
    status: AnnouncementStatus
    audience_label: str | None
    publish_at: datetime | None
    created_at: datetime
    updated_at: datetime
    edited_at: datetime | None
    excerpt: str
    attachment_count: int
    # True while the pin is in force: pinned, and its end time not yet passed.
    is_pinned: bool = False
    is_unread: bool = False


class AnnouncementFeed(BaseModel):
    unread_count: int
    latest_unread: AnnouncementSummary | None
    pinned: list[AnnouncementSummary] = Field(default_factory=list)
    # Newest unpinned announcements, so pinned ones are not listed twice.
    recent: list[AnnouncementSummary]


class AnnouncementReader(BaseModel):
    user_id: uuid.UUID
    name: str
    read_at: datetime


class MarkAllReadResult(BaseModel):
    marked: int


class AudienceOptions(BaseModel):
    roles: list[AudienceReference]
    locations: list[AudienceReference]
    organizations: list[AudienceReference]
    attachment: dict[str, object]
