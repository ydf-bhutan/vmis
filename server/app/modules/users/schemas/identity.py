from typing import ClassVar

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.shared.workflow_schemas import PatchInput


class UsernameAvailabilityInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    username: str = Field(min_length=3, max_length=100, pattern=r"^[A-Za-z0-9_.-]+$")

    @field_validator("username")
    @classmethod
    def normalize(cls, value: str) -> str:
        return value.lower()


class UsernameAvailabilityRead(BaseModel):
    username: str
    available: bool


class AccountIdentityUpdate(PatchInput):
    nullable_fields: ClassVar[frozenset[str]] = frozenset({"middle_name", "last_name"})
    first_name: str | None = Field(None, min_length=1, max_length=100)
    middle_name: str | None = Field(None, max_length=100)
    last_name: str | None = Field(None, max_length=100)
    username: str | None = Field(
        None, min_length=3, max_length=100, pattern=r"^[A-Za-z0-9_.-]+$"
    )

    @field_validator("first_name")
    @classmethod
    def name_not_blank(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            raise ValueError("First name is required")
        return value.strip() if value is not None else None

    @field_validator("username")
    @classmethod
    def username_case(cls, value: str | None) -> str | None:
        return value.lower() if value else value
