import uuid
from datetime import date, datetime
from enum import StrEnum
from typing import Annotated, Literal
from urllib.parse import urlsplit

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from app.modules.resources.youtube import normalize_youtube_url


class ResourceStatus(StrEnum):
    DRAFT = "DRAFT"
    ACTIVE = "ACTIVE"
    ARCHIVED = "ARCHIVED"


ResourceName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
]


class ResourceFields(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: ResourceName
    resource_category_id: uuid.UUID
    resource_date: date
    description: str = Field(default="", max_length=100_000)
    youtube_url: str | None = Field(default=None, max_length=2048)
    learning_platform_url: str | None = Field(default=None, max_length=2048)
    access_all: bool = True
    is_public: bool = False
    role_ids: list[uuid.UUID] = Field(default_factory=list, max_length=10)

    @field_validator("youtube_url")
    @classmethod
    def validate_youtube_url(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        return normalize_youtube_url(value)

    @field_validator("learning_platform_url")
    @classmethod
    def validate_platform_url(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        value = value.strip()
        try:
            parsed = urlsplit(value)
            if (
                parsed.scheme != "https"
                or not parsed.hostname
                or parsed.username is not None
                or parsed.password is not None
                or any(char.isspace() or ord(char) < 32 for char in value)
                or "\\" in value
            ):
                raise ValueError
            _ = parsed.port
        except ValueError:
            raise ValueError("Enter a valid HTTPS learning platform link") from None
        return value

    @model_validator(mode="after")
    def valid_access(self):
        if self.youtube_url and self.learning_platform_url:
            raise ValueError("Choose one material format for each resource")
        if self.is_public and not self.access_all:
            raise ValueError("Public resources must be available to everyone")
        if self.access_all and self.role_ids:
            raise ValueError("Everyone cannot be combined with individual roles")
        if not self.access_all and not self.role_ids:
            raise ValueError("Select Everyone or at least one role")
        if len(self.role_ids) != len(set(self.role_ids)):
            raise ValueError("Access roles must not contain duplicates")
        return self


class ResourceCreate(ResourceFields):
    action: Literal["DRAFT", "ACTIVE"] = "ACTIVE"
    attachment_file_ids: list[uuid.UUID] = Field(default_factory=list, max_length=20)

    @model_validator(mode="after")
    def unique_attachments(self):
        if len(self.attachment_file_ids) != len(set(self.attachment_file_ids)):
            raise ValueError("Attachments must not contain duplicates")
        if (
            self.youtube_url or self.learning_platform_url
        ) and self.attachment_file_ids:
            raise ValueError("Choose one material format for each resource")
        return self


class ResourceUpdate(ResourceFields):
    status: Literal["DRAFT", "ACTIVE"] | None = None
    attachment_file_ids: list[uuid.UUID] = Field(default_factory=list, max_length=20)

    @model_validator(mode="after")
    def unique_attachments(self):
        if len(self.attachment_file_ids) != len(set(self.attachment_file_ids)):
            raise ValueError("Attachments must not contain duplicates")
        if (
            self.youtube_url or self.learning_platform_url
        ) and self.attachment_file_ids:
            raise ValueError("Choose one material format for each resource")
        return self


class AttachmentInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    file_id: uuid.UUID


class ReferenceRead(BaseModel):
    id: uuid.UUID
    code: str | None = None
    name: str


class ResourceAttachmentRead(BaseModel):
    id: uuid.UUID
    file_id: uuid.UUID
    file_name: str
    file_size: int
    mime_type: str
    created_at: datetime


class ResourceRead(BaseModel):
    id: uuid.UUID
    name: str
    category: ReferenceRead
    resource_date: date
    description: str
    youtube_video_id: str | None
    learning_platform_url: str | None = None
    status: ResourceStatus
    access_all: bool
    is_public: bool
    access_label: str
    roles: list[ReferenceRead]
    attachments: list[ResourceAttachmentRead]
    archived_at: datetime | None
    created_at: datetime
    updated_at: datetime


class ResourceSummary(BaseModel):
    id: uuid.UUID
    name: str
    category: ReferenceRead
    resource_date: date
    status: ResourceStatus
    is_public: bool
    access_label: str
    attachment_count: int
    youtube_video_id: str | None
    learning_platform_url: str | None = None
    created_at: datetime
    updated_at: datetime


class ResourceOptions(BaseModel):
    categories: list[ReferenceRead]
    roles: list[ReferenceRead]
    attachment: dict[str, object]


class PublicResourceSummary(BaseModel):
    id: uuid.UUID
    name: str
    category: ReferenceRead
    resource_date: date
    attachment_count: int
    youtube_video_id: str | None
    learning_platform_url: str | None = None


class PublicResourceAttachment(BaseModel):
    id: uuid.UUID
    file_name: str
    file_size: int
    mime_type: str


class PublicResourceRead(PublicResourceSummary):
    description: str
    attachments: list[PublicResourceAttachment]


class PublicResourceDownload(BaseModel):
    download_url: str
    expires_at: datetime
