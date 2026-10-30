import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.shared.catalog_limits import (
    CATALOG_DESCRIPTION_MAX_LENGTH,
    CATALOG_NAME_MAX_LENGTH,
)


class VolunteerTermCreate(BaseModel):
    name: str = Field(min_length=1, max_length=CATALOG_NAME_MAX_LENGTH)
    description: str | None = Field(
        default=None, max_length=CATALOG_DESCRIPTION_MAX_LENGTH
    )
    duration_years: int = Field(ge=1, le=100)

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Volunteer term name cannot be blank")
        return value

    @field_validator("description")
    @classmethod
    def normalize_description(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None


class VolunteerTermUpdate(VolunteerTermCreate):
    pass


class VolunteerTermRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: str | None
    duration_years: int
    is_active: bool
    created_at: datetime
    updated_at: datetime
