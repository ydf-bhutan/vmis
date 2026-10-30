import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.shared.catalog_limits import (
    CATALOG_DESCRIPTION_MAX_LENGTH,
    CATALOG_NAME_MAX_LENGTH,
)


class FocusAreaCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=CATALOG_NAME_MAX_LENGTH)
    description: str | None = Field(
        default=None, max_length=CATALOG_DESCRIPTION_MAX_LENGTH
    )

    @field_validator("name", mode="before")
    @classmethod
    def normalize_name(cls, value):
        return value.strip() if isinstance(value, str) else value

    @field_validator("description")
    @classmethod
    def normalize_description(cls, value: str | None) -> str | None:
        return value.strip() or None if value is not None else None


class FocusAreaRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    name: str
    description: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime
