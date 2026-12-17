from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class EventSettingsRead(BaseModel):
    auto_finalize_enabled: bool
    auto_finalize_after_days: int
    version: int
    updated_at: datetime | None


class EventSettingsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    auto_finalize_enabled: bool
    auto_finalize_after_days: int = Field(ge=1, le=90)
    version: int = Field(ge=0)
