from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class EventSettingsRead(BaseModel):
    auto_finalize_enabled: bool
    auto_finalize_after_days: int
    minimum_gap_minutes: int
    admins_earn_service_hours: bool
    version: int
    updated_at: datetime | None


class EventSettingsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    auto_finalize_enabled: bool
    auto_finalize_after_days: int = Field(ge=1, le=90)
    minimum_gap_minutes: int | None = Field(default=None, ge=0, le=1440, strict=True)
    # Omitted by older clients, which must not change it.
    admins_earn_service_hours: bool | None = None
    version: int = Field(ge=0)
