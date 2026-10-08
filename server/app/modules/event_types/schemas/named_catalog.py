import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, StrictBool, field_validator


class CatalogCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=150)
    description: str | None = Field(default=None, max_length=10_000)

    @field_validator("name", mode="before")
    @classmethod
    def normalize_name(cls, value):
        return value.strip() if isinstance(value, str) else value

    @field_validator("description")
    @classmethod
    def normalize_description(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip() or None


class EventTypeCreate(CatalogCreate):
    name: str = Field(min_length=1, max_length=100)


class SkillCreate(CatalogCreate):
    pass


class OccupationCreate(CatalogCreate):
    pass


class CatalogStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    is_active: StrictBool


class CatalogRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    name: str
    description: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class EventTypeRead(CatalogRead):
    pass


class SkillRead(CatalogRead):
    pass


class OccupationRead(CatalogRead):
    pass
