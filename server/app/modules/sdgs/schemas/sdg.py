import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class SDGCreate(BaseModel):
    number: int | None = Field(default=None, ge=1)
    name: str = Field(min_length=1, max_length=150)
    description: str | None = Field(default=None, max_length=10_000)

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("SDG name cannot be blank")
        return value

    @field_validator("description")
    @classmethod
    def normalize_description(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None


class SDGUpdate(SDGCreate):
    is_active: bool | None = None


class SDGStatusUpdate(BaseModel):
    is_active: bool


class SDGRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    number: int
    name: str
    description: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime
