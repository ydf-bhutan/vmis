import uuid
from datetime import datetime
from typing import Literal
from urllib.parse import parse_qsl, unquote, urlsplit

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    field_validator,
)

from app.shared.text import single_line

Category = Literal["SYSTEM", "WORKFLOW", "EVENT", "RECOGNITION"]


Channel = Literal["IN_APP", "EMAIL"]


def subject_line(value: str) -> str:
    """A saved name may hold tabs or line breaks that an email subject cannot."""
    return single_line(value)[:200]


class NotificationSend(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    type: str = Field(
        min_length=1, max_length=100, pattern=r"^[A-Za-z][A-Za-z0-9_.-]*$"
    )
    category: Category = "SYSTEM"
    title: str = Field(min_length=1, max_length=200)
    body: str = Field(min_length=1, max_length=10000)
    recipient_ids: list[uuid.UUID] = Field(min_length=1, max_length=500)
    channels: list[Channel] = Field(
        default=["IN_APP", "EMAIL"], min_length=1, max_length=2
    )
    action_path: str | None = Field(None, max_length=1000)
    email_subject: str | None = Field(default=None, min_length=1, max_length=200)
    email_body: str | None = Field(default=None, min_length=1, max_length=10000)
    expires_at: AwareDatetime | None = None
    idempotency_key: str = Field(min_length=1, max_length=200)

    @field_validator(
        "type",
        "title",
        "body",
        "action_path",
        "email_subject",
        "email_body",
        "idempotency_key",
    )
    @classmethod
    def database_safe_text(cls, value: str | None):
        if value and any(ord(c) == 0 or 0xD800 <= ord(c) <= 0xDFFF for c in value):
            raise ValueError("Text must contain valid Unicode without null characters")
        return value

    @field_validator("title", "email_subject")
    @classmethod
    def safe_headers(cls, value: str | None):
        if value and any(ord(c) < 32 or ord(c) == 127 for c in value):
            raise ValueError("Title/subject cannot contain control characters")
        return value

    @field_validator("action_path")
    @classmethod
    def safe_path(cls, value: str | None):
        if value:
            parsed = urlsplit(value)
            decoded_path = unquote(parsed.path)
            if (
                not value.startswith("/")
                or value.startswith("//")
                or "\\" in value
                or parsed.scheme
                or parsed.netloc
                or decoded_path.startswith("//")
                or "\\" in decoded_path
                or any(ord(c) < 32 for c in decoded_path)
                or any(ord(c) < 32 for c in value)
            ):
                raise ValueError("Action must be a relative application path")
            if any(
                key.lower() in {"token", "password", "secret"}
                for key, _ in parse_qsl(parsed.query)
            ):
                raise ValueError("Private tokens must not appear in notification links")
        return value

    @field_validator("channels", "recipient_ids")
    @classmethod
    def unique_values(cls, value):
        if len(value) != len(set(value)):
            raise ValueError("Duplicate channels/recipients are not allowed")
        return value


class NotificationContext(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message_id: uuid.UUID


class NotificationRead(BaseModel):
    id: uuid.UUID
    message_id: uuid.UUID
    type: str
    category: str
    title: str
    body: str
    action_path: str | None
    read_at: datetime | None
    created_at: datetime


class ReadUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    is_read: StrictBool = True


class ReadAll(BaseModel):
    model_config = ConfigDict(extra="forbid")
    # The newest item the reader has seen; later arrivals stay unread.
    up_to: AwareDatetime | None = None


class PreferenceUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    in_app: StrictBool
    email: StrictBool
