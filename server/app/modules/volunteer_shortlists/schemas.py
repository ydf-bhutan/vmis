import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ShortlistCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=150)
    purpose: str = Field(default="", max_length=2000)


class VersionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: int = Field(ge=1)


class ShortlistUpdate(ShortlistCreate, VersionInput):
    pass


class MembershipInput(VersionInput):
    volunteer_ids: list[uuid.UUID] = Field(min_length=1, max_length=100)

    @field_validator("volunteer_ids")
    @classmethod
    def unique_ids(cls, values):
        return sorted(set(values))


class ShortlistRead(BaseModel):
    id: uuid.UUID
    name: str
    purpose: str
    status: str
    version: int
    volunteer_count: int
    created_at: datetime
    updated_at: datetime


class CandidateRead(BaseModel):
    user_id: uuid.UUID
    username: str
    name: str
    location: str | None
    shortlisted: bool
