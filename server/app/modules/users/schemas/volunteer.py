import uuid
from datetime import UTC, date, datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.modules.users.models import GenderCode, UserStatus
from app.shared.phone import RegistrationPhone


class VolunteerRegister(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr = Field(max_length=255)
    username: str | None = Field(
        default=None, min_length=3, max_length=100, pattern=r"^[A-Za-z0-9_.-]+$"
    )
    password: str = Field(min_length=12, max_length=128)
    first_name: str = Field(min_length=1, max_length=100)
    middle_name: str | None = Field(default=None, max_length=100)
    last_name: str | None = Field(default=None, max_length=100)
    date_of_birth: date | None = None
    gender: GenderCode | None = None
    phone: RegistrationPhone | None = None

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.lower()

    @field_validator("username")
    @classmethod
    def normalize_username(cls, value: str | None) -> str | None:
        return value.lower() if value else None

    @field_validator("first_name")
    @classmethod
    def require_nonblank_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Name cannot be blank")
        return value

    @field_validator("middle_name", "last_name", mode="before")
    @classmethod
    def normalize_optional_name(cls, value: object) -> object:
        return (value.strip() or None) if isinstance(value, str) else value

    @field_validator("date_of_birth")
    @classmethod
    def require_past_birth_date(cls, value: date | None) -> date | None:
        if value is not None and value >= datetime.now(UTC).date():
            raise ValueError("Date of birth must be in the past")
        return value


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: EmailStr
    username: str
    status: UserStatus


class VolunteerRead(UserRead):
    first_name: str
    middle_name: str | None
    last_name: str | None
