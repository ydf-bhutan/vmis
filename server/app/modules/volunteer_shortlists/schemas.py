import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.modules.users.models.enums import GenderCode

ShortlistKind = Literal["volunteer", "coordinator"]
AssignmentType = Literal["ORGANIZATION", "ADMINISTRATIVE_AREA"]
SelectionMethod = Literal["all", "draw", "ranked"]
RankingSignal = Literal[
    "verified_hours", "attended_events", "preferred_location", "event_threshold"
]


class RankingPreferences(BaseModel):
    model_config = ConfigDict(extra="forbid")
    preferred_location_id: uuid.UUID | None = None
    preferred_min_events: int | None = Field(default=None, ge=1, le=10000)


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
    method: SelectionMethod
    eligible_count: int
    selected_count: int
    capacity: int | None
    waitlist_capacity: int | None = None
    applied_at: datetime
    ranking: list[RankingSignal] = Field(default_factory=list)
    preference_labels: dict[str, str] = Field(default_factory=dict)
    algorithm: str | None = None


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
    gender: GenderCode | None = None
    min_events: int | None = Field(default=None, ge=1, le=10000)
    min_age: int | None = Field(default=None, ge=0, le=120)
    max_age: int | None = Field(default=None, ge=0, le=120)
    min_hours: Decimal | None = Field(default=None, ge=0, le=1000000, decimal_places=2)
    max_hours: Decimal | None = Field(default=None, ge=0, le=1000000, decimal_places=2)


class SelectionInput(VersionInput):
    previous_run_id: uuid.UUID | None = None
    method: SelectionMethod
    capacity: int | None = Field(default=None, ge=1, le=5000)
    waitlist_capacity: int | None = Field(default=None, ge=0, le=5000)
    criteria: SelectionCriteria
    rationale: str = Field(default="", max_length=500)
    ranking: list[RankingSignal] = Field(default_factory=list, max_length=4)
    preferences: RankingPreferences = Field(default_factory=RankingPreferences)

    @field_validator("rationale")
    @classmethod
    def strip_rationale(cls, value: str) -> str:
        return value.strip()

    @model_validator(mode="after")
    def validate_policy(self):
        if (self.method != "all") != (self.capacity is not None):
            raise ValueError("Enter the number of places for a limited selection")
        if self.waitlist_capacity is not None and self.method != "ranked":
            raise ValueError("A waitlist limit applies only to ranked selection")
        if self.method != "ranked" and self.ranking:
            raise ValueError("Ranking priorities apply only to ranked selection")
        if len(set(self.ranking)) != len(self.ranking):
            raise ValueError("Use each ranking priority once")
        if ("preferred_location" in self.ranking) != bool(
            self.preferences.preferred_location_id
        ):
            raise ValueError("Supply the preferred location for location ranking")
        if ("event_threshold" in self.ranking) != bool(
            self.preferences.preferred_min_events
        ):
            raise ValueError("Supply the preferred event count for attendance ranking")
        return self


class SelectionApply(SelectionInput):
    run_id: uuid.UUID
    preview_digest: str = Field(pattern="^[0-9a-f]{64}$")
    tie_choices: list[uuid.UUID] = Field(default_factory=list, max_length=100)
    delegate_tie: bool = False
    waitlist_tie_choices: list[uuid.UUID] = Field(default_factory=list, max_length=100)
    delegate_waitlist_tie: bool = False


class ShortlistChatRef(BaseModel):
    model_config = ConfigDict(extra="forbid")
    conversation_id: uuid.UUID
    turn_id: uuid.UUID
    create: bool = False


class ChatSelectionPreview(SelectionInput):
    history: ShortlistChatRef | None = None


class ChatSelectionApply(SelectionApply):
    history: ShortlistChatRef | None = None


class TieCandidate(BaseModel):
    id: uuid.UUID
    name: str
    username: str


class SelectionPreview(BaseModel):
    digest: str
    eligible_count: int
    selected_count: int
    waitlisted_count: int | None = None
    missing_evidence_count: int = 0
    criteria_labels: dict[str, str]
    ranking: list[RankingSignal] = Field(default_factory=list)
    preference_labels: dict[str, str] = Field(default_factory=dict)
    tie_count: int = 0
    tie_places: int = 0
    tie_candidates: list[TieCandidate] = Field(default_factory=list)
    waitlist_tie_count: int = 0
    waitlist_tie_places: int = 0
    waitlist_tie_candidates: list[TieCandidate] = Field(default_factory=list)


class SelectionResultRead(BaseModel):
    position: int
    name: str
    username: str
    evidence: dict[RankingSignal, str | None] = Field(default_factory=dict)


class CandidateRead(BaseModel):
    user_id: uuid.UUID
    username: str
    name: str
    location: str | None
    shortlisted: bool
    verified_participation_hours: Decimal | None = None
    verified_coordinator_hours: Decimal | None = None
