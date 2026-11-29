import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

ShortlistKind = Literal["volunteer", "coordinator"]
AssignmentType = Literal["ORGANIZATION", "ADMINISTRATIVE_AREA"]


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


class SelectionSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    method: Literal["all", "draw"]
    eligible_count: int
    selected_count: int
    capacity: int | None
    applied_at: datetime


class ShortlistRead(BaseModel):
    id: uuid.UUID
    name: str
    purpose: str
    status: str
    version: int
    volunteer_count: int
    created_at: datetime
    updated_at: datetime
    selection: SelectionSummary | None = None


class SelectionCriteria(BaseModel):
    model_config = ConfigDict(extra="forbid")
    country_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None
    organization_id: uuid.UUID | None = None
    qualification_id: uuid.UUID | None = None
    skill_id: uuid.UUID | None = None
    min_age: int | None = Field(default=None, ge=0, le=120)
    max_age: int | None = Field(default=None, ge=0, le=120)
    min_hours: Decimal | None = Field(default=None, ge=0, le=1000000, decimal_places=2)
    max_hours: Decimal | None = Field(default=None, ge=0, le=1000000, decimal_places=2)


class SelectionInput(VersionInput):
    previous_run_id: uuid.UUID | None = None
    method: Literal["all", "draw"]
    capacity: int | None = Field(default=None, ge=1, le=5000)
    criteria: SelectionCriteria
    rationale: str = Field(default="", max_length=500)

    @field_validator("rationale")
    @classmethod
    def strip_rationale(cls, value: str) -> str:
        return value.strip()

    @model_validator(mode="after")
    def validate_policy(self):
        if (self.method == "draw") != (self.capacity is not None):
            raise ValueError("Enter a capacity for a random draw only")
        if (
            any(
                self.criteria.model_dump(exclude_none=True).get(key) is not None
                for key in ("country_id", "location_id", "min_age", "max_age")
            )
            and not self.rationale
        ):
            raise ValueError("Explain why age or location is required")
        return self


class SelectionApply(SelectionInput):
    run_id: uuid.UUID
    preview_digest: str = Field(pattern="^[0-9a-f]{64}$")


class ShortlistChatRef(BaseModel):
    model_config = ConfigDict(extra="forbid")
    conversation_id: uuid.UUID
    turn_id: uuid.UUID
    create: bool = False


class ChatSelectionPreview(SelectionInput):
    history: ShortlistChatRef | None = None


class ChatSelectionApply(SelectionApply):
    history: ShortlistChatRef | None = None


class SelectionPreview(BaseModel):
    digest: str
    eligible_count: int
    selected_count: int
    missing_evidence_count: int = 0
    criteria_labels: dict[str, str]


class SelectionResultRead(BaseModel):
    position: int
    name: str
    username: str


class CandidateRead(BaseModel):
    user_id: uuid.UUID
    username: str
    name: str
    location: str | None
    shortlisted: bool
    verified_participation_hours: Decimal | None = None
    verified_coordinator_hours: Decimal | None = None
