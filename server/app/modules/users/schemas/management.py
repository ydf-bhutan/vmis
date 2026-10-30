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
    status: UserStatus
    full_name: str | None
    cid: str | None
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
    chiwog: str | None = None
    roles: list[UserRoleRead]
    permissions: list[str]
    invitation_status: Literal["PENDING", "ACCEPTED", "NOT_APPLICABLE"]
    email_verified_at: datetime | None
    last_login_at: datetime | None
    created_at: datetime
    updated_at: datetime


class ManagedUserDetailRead(ManagedUserRead):
    motivation: str | None


class ManagedUserCreate(BaseModel):
    """Fields collected when an administrator invites a new user."""

    model_config = ConfigDict(extra="forbid")

    email: EmailStr = Field(max_length=255)
    full_name: str = Field(min_length=1, max_length=200)
    cid: str | None = Field(default=None, pattern=r"^\d{11}$")
    phone: str = Field(pattern=r"^\+?[0-9][0-9\s-]{6,28}[0-9]$")
    date_of_birth: date
    gender: GenderCode
    marital_status: MaritalStatusCode
    qualification: str | None = Field(default=None, max_length=255)
    country: str = Field(min_length=1, max_length=150)
    volunteer_term: str = Field(min_length=1, max_length=150)
    organization: str | None = Field(default=None, max_length=255)
    dzongkhag: str = Field(min_length=1, max_length=200)
    gewog: str = Field(min_length=1, max_length=200)
    chiwog: str | None = Field(default=None, max_length=200)
    role_id: uuid.UUID

    @field_validator("email")
    @classmethod
    def normalize_invitation_email(cls, value: str) -> str:
        return value.lower()

    @field_validator(
        "full_name",
        "phone",
        "country",
        "volunteer_term",
        "dzongkhag",
        "gewog",
    )
    @classmethod
    def normalize_invitation_required_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Value cannot be blank")
        return value

    @field_validator("cid", "qualification", "organization", "chiwog")
    @classmethod
    def normalize_invitation_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip() or None

    @field_validator("date_of_birth")
    @classmethod
    def require_invitee_past_birth_date(cls, value: date) -> date:
        if value >= datetime.now(UTC).date():
            raise ValueError("Date of birth must be in the past")
        return value


class ManagedUserUpdate(ManagedUserCreate):
    role_id: uuid.UUID | None = Field(default=None, description="Omit or use null to preserve all current roles. A supplied ID explicitly replaces the role selection.")


class UserStatusUpdate(BaseModel):
    status: Literal[UserStatus.ACTIVE, UserStatus.DEACTIVATED]


class AccessLinkRead(BaseModel):
    purpose: Literal["INVITATION", "RECOVERY"]
    sent_to: EmailStr
