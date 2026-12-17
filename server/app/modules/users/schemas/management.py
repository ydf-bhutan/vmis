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
    last_name: str | None
    full_name: str | None
    avatar_file_id: uuid.UUID | None = None
    roles: list[UserRoleRead]
    permissions: list[str]
    invitation_status: Literal["PENDING", "ACCEPTED", "NOT_APPLICABLE"]
    email_verified_at: datetime | None
    last_login_at: datetime | None
    created_at: datetime
    updated_at: datetime


class ManagedUserDetailRead(ManagedUserRead):
    can_view_volunteer_profile: bool = False
    can_view_coordinator_profile: bool = False
    can_manage_profile: bool = False


class ManagedAccountIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: EmailStr = Field(max_length=255)
    username: str | None = Field(
        None, min_length=3, max_length=100, pattern=r"^[A-Za-z0-9_.-]+$"
    )
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str | None = Field(None, max_length=100)

    @field_validator("email", "username")
    @classmethod
    def normalized_identifier(cls, value: str | None) -> str | None:
        return value.lower() if value else value

    @field_validator("first_name")
    @classmethod
    def nonblank_name(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("First name is required")
        return value.strip()

    @field_validator("last_name", mode="before")
    @classmethod
    def optional_name(cls, value):
        return value.strip() or None if isinstance(value, str) else value


class ManagedUserCreate(ManagedAccountIdentity):
    role_id: uuid.UUID


class ManagedUserUpdate(ManagedAccountIdentity):
    role_id: uuid.UUID | None = None


class UserStatusUpdate(BaseModel):
    status: Literal[UserStatus.ACTIVE, UserStatus.DEACTIVATED]


class AccessLinkRead(BaseModel):
    purpose: Literal["INVITATION", "RECOVERY"]
    sent_to: EmailStr
