import uuid
from datetime import UTC, date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.modules.users.models import GenderCode, MaritalStatusCode, UserStatus


class UserRoleRead(BaseModel):
    id: uuid.UUID
    code: str
    name: str


class ManagedUserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: EmailStr
    username: str
    status: UserStatus
    first_name: str | None
    middle_name: str | None
    last_name: str | None
    date_of_birth: date | None
    gender: GenderCode | None
    marital_status: MaritalStatusCode | None
    phone: str | None
    qualification: str | None
    country: str | None
    volunteer_term: str | None
    organization: str | None
    dzongkhag: str | None
    gewog: str | None
    village: str | None
    reason_for_joining: str | None
    roles: list[UserRoleRead]
    email_verified_at: datetime | None
    last_login_at: datetime | None
    created_at: datetime
    updated_at: datetime


class ManagedUserWrite(BaseModel):
    email: EmailStr = Field(max_length=255)
    username: str = Field(min_length=3, max_length=100, pattern=r"^[A-Za-z0-9_.-]+$")
    first_name: str = Field(min_length=1, max_length=100)
    middle_name: str | None = Field(default=None, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    date_of_birth: date | None = None
    gender: GenderCode | None = None
    marital_status: MaritalStatusCode | None = None
    phone: str | None = Field(default=None, max_length=30)
    qualification: str = Field(min_length=1, max_length=150)
    country: str = Field(min_length=1, max_length=100)
    volunteer_term: str = Field(min_length=1, max_length=100)
    organization: str | None = Field(default=None, max_length=200)
    dzongkhag: str = Field(min_length=1, max_length=100)
    gewog: str = Field(min_length=1, max_length=100)
    village: str = Field(min_length=1, max_length=150)
    reason_for_joining: str = Field(min_length=1, max_length=2000)
    role_id: uuid.UUID

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.lower()

    @field_validator("username")
    @classmethod
    def normalize_username(cls, value: str) -> str:
        return value.lower()

    @field_validator(
        "first_name",
        "last_name",
        "qualification",
        "country",
        "volunteer_term",
        "dzongkhag",
        "gewog",
        "village",
        "reason_for_joining",
    )
    @classmethod
    def normalize_required_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Value cannot be blank")
        return value

    @field_validator("middle_name", "phone", "organization")
    @classmethod
    def normalize_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip() or None

    @field_validator("date_of_birth")
    @classmethod
    def require_past_birth_date(cls, value: date | None) -> date | None:
        if value is not None and value >= datetime.now(UTC).date():
            raise ValueError("Date of birth must be in the past")
        return value


class ManagedUserCreate(ManagedUserWrite):
    pass


class ManagedUserUpdate(ManagedUserWrite):
    pass


class UserStatusUpdate(BaseModel):
    status: Literal[UserStatus.ACTIVE, UserStatus.DEACTIVATED]


class AccessLinkRead(BaseModel):
    purpose: Literal["INVITATION", "RECOVERY"]
    sent_to: EmailStr
