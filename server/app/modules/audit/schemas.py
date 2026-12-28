import uuid
from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    JsonValue,
    model_validator,
)

Outcome = Literal["succeeded", "denied", "failed"]


class AuditEvent(BaseModel):
    """Immutable event-time evidence transferred from a producer to the worker."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    id: uuid.UUID
    actor_user_id: uuid.UUID | None
    actor_type: Literal["user", "system", "unknown"]
    actor_snapshot: dict[str, JsonValue]
    target_snapshot: dict[str, JsonValue]
    action: str = Field(min_length=1, max_length=100)
    entity_type: str = Field(min_length=1, max_length=100)
    entity_id: uuid.UUID
    changes: dict[str, JsonValue]
    outcome: Outcome
    reason_code: str | None = Field(max_length=80)
    correlation_id: uuid.UUID
    created_at: AwareDatetime


class IngestionStatus(BaseModel):
    pending_count: int
    retrying_count: int
    failed_count: int
    oldest_pending_at: datetime | None


class AuditIdentity(BaseModel):
    id: uuid.UUID | None
    name: str
    email: str | None = None
    type: str
    roles: list[str] = Field(default_factory=list)
    scope: dict[str, str] = Field(default_factory=dict)
    source_unavailable: bool | None = None
    live_user_url: str | None = None


class AuditLogRead(BaseModel):
    id: uuid.UUID
    created_at: datetime
    action: str
    entity_type: str
    entity_id: uuid.UUID
    actor: AuditIdentity
    target: AuditIdentity
    changes: dict[str, Any]
    outcome: str
    reason_code: str | None
    correlation_id: uuid.UUID | None


class AuditFilters(BaseModel):
    search: str | None = Field(default=None, max_length=255)
    action: str | None = Field(default=None, max_length=100)
    actor_id: uuid.UUID | None = None
    target_id: uuid.UUID | None = None
    outcome: Literal["succeeded", "denied", "failed", "unavailable"] | None = None
    start: AwareDatetime | None = None
    end: AwareDatetime | None = None

    @model_validator(mode="after")
    def validate_range(self):
        if self.start and self.end and self.start >= self.end:
            raise ValueError("End must be after start")
        return self


Schedule = Literal["hourly", "daily", "weekly"]
RetentionDays = Annotated[int, Field(ge=7, le=3650)]


class RetentionOptions(BaseModel):
    retention_days: RetentionDays = 365
    enabled: bool = False
    schedule: Schedule = "daily"


class RetentionUpdate(RetentionOptions):
    version: int = Field(ge=0)
    confirm_expiration: bool = False


class CleanupRunRead(BaseModel):
    id: uuid.UUID
    status: str
    started_at: datetime
    finished_at: datetime | None
    cutoff: datetime
    deleted_count: int
    failure_code: str | None


class RetentionRead(RetentionOptions):
    version: int
    updated_at: datetime | None
    next_run_at: datetime | None
    timezone: Literal["UTC"] = "UTC"
    last_run: CleanupRunRead | None
    last_successful_run: CleanupRunRead | None


class RetentionPreview(BaseModel):
    cutoff: datetime
    eligible_count: int
