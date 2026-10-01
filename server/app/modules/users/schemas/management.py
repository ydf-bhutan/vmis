import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.modules.users.models import UserStatus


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
    roles: list[UserRoleRead]
    email_verified_at: datetime | None
    last_login_at: datetime | None
    created_at: datetime
    updated_at: datetime


class ManagedUserCreate(BaseModel):
    email: EmailStr = Field(max_length=255)
    username: str = Field(min_length=3, max_length=100, pattern=r"^[A-Za-z0-9_.-]+$")
    first_name: str = Field(min_length=1, max_length=100)
    middle_name: str | None = Field(default=None, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    phone: str | None = Field(default=None, max_length=30)
    role_id: uuid.UUID

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.lower()

    @field_validator("username")
    @classmethod
    def normalize_username(cls, value: str) -> str:
        return value.lower()

    @field_validator("first_name", "last_name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Name cannot be blank")
        return value


class UserStatusUpdate(BaseModel):
    status: Literal[UserStatus.ACTIVE, UserStatus.DEACTIVATED]


class AccessLinkRead(BaseModel):
    purpose: Literal["INVITATION", "RECOVERY"]
    sent_to: EmailStr
