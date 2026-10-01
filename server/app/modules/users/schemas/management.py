import re
import uuid
from datetime import UTC, date, datetime
from typing import Literal, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    field_validator,
    model_validator,
)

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
    phone: str | None
    contact_no: str | None
    date_of_birth: date | None
    gender: GenderCode | None
    marital_status: MaritalStatusCode | None
    qualification: str | None
    country: str | None
    volunteer_term: str | None
    organization: str | None
    dzongkhag: str | None
    gewog: str | None
    village: str | None
    account_active: bool
    roles: list[UserRoleRead]
    email_verified_at: datetime | None
    last_login_at: datetime | None
    created_at: datetime
    updated_at: datetime


class ManagedUserCreate(BaseModel):
    email: EmailStr = Field(max_length=255)
    username: str | None = Field(
        default=None, min_length=3, max_length=100, pattern=r"^[A-Za-z0-9_.-]+$"
    )
    first_name: str | None = Field(default=None, min_length=1, max_length=100)
    middle_name: str | None = Field(default=None, max_length=100)
    last_name: str | None = Field(default=None, min_length=1, max_length=100)
    contact_no: str = Field(min_length=7, max_length=30)
    date_of_birth: date
    gender: GenderCode
    marital_status: MaritalStatusCode
    qualification: str | None = Field(default=None, max_length=150)
    country: str = Field(min_length=1, max_length=100)
    volunteer_term: str = Field(min_length=1, max_length=100)
    organization: str | None = Field(default=None, max_length=200)
    dzongkhag: str = Field(min_length=1, max_length=100)
    gewog: str = Field(min_length=1, max_length=100)
    village: str = Field(min_length=1, max_length=150)
    role_id: uuid.UUID
    account_active: bool = True

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.lower()

    @field_validator("username")
    @classmethod
    def normalize_username(cls, value: str | None) -> str | None:
        return value.lower() if value else None

    @field_validator("first_name", "last_name")
    @classmethod
    def normalize_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("Name cannot be blank")
        return value

    @field_validator(
        "qualification",
        "organization",
    )
    @classmethod
    def strip_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None

    @field_validator(
        "country",
        "volunteer_term",
        "dzongkhag",
        "gewog",
        "village",
    )
    @classmethod
    def require_nonblank_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Value cannot be blank")
        return value

    @field_validator("contact_no")
    @classmethod
    def validate_contact_no(cls, value: str) -> str:
        value = value.strip()
        if not re.fullmatch(r"\+?[0-9][0-9 ()-]{5,28}[0-9]", value):
            raise ValueError("Contact number has an invalid format")
        return value

    @field_validator("date_of_birth")
    @classmethod
    def require_past_birth_date(cls, value: date) -> date:
        if value >= datetime.now(UTC).date():
            raise ValueError("Date of birth must be in the past")
        return value


class UserStatusUpdate(BaseModel):
    status: Literal[UserStatus.ACTIVE, UserStatus.DEACTIVATED] | None = None
    account_active: bool | None = None

    @model_validator(mode="after")
    def validate_status(self) -> Self:
        if self.status is None and self.account_active is None:
            raise ValueError("Either status or account_active is required")
        if self.status is not None and self.account_active is not None:
            expected = self.status == UserStatus.ACTIVE
            if self.account_active != expected:
                raise ValueError("status and account_active do not match")
        return self

    @property
    def resolved_status(self) -> UserStatus:
        if self.status is not None:
            return self.status
        return UserStatus.ACTIVE if self.account_active else UserStatus.DEACTIVATED


class AccessLinkRead(BaseModel):
    purpose: Literal["INVITATION", "RECOVERY"]
    sent_to: EmailStr
