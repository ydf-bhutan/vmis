import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator


class ScheduleWindow(BaseModel):
    model_config = ConfigDict(extra="forbid")

    start_at: AwareDatetime
    end_at: AwareDatetime

    @model_validator(mode="after")
    def valid_window(self):
        if self.end_at <= self.start_at:
            raise ValueError("End time must be after start time")
        return self


class EventScheduleCheck(ScheduleWindow):
    event_id: uuid.UUID | None = None
    sessions: list[ScheduleWindow] = Field(default_factory=list, max_length=366)

    @model_validator(mode="after")
    def valid_sessions(self):
        if self.sessions and (
            self.sessions[0].start_at != self.start_at
            or self.sessions[-1].end_at != self.end_at
            or any(
                a.end_at > b.start_at for a, b in zip(self.sessions, self.sessions[1:])
            )
        ):
            raise ValueError("Sessions must match the event dates and be in order")
        return self


class EventSessionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    start_at: datetime
    end_at: datetime
    service_hours: Decimal = Field(gt=0, max_digits=6, decimal_places=2)


class EventSessionRead(BaseModel):
    id: uuid.UUID
    session_order: int
    session_date: date
    start_at: datetime
    end_at: datetime
    service_hours: Decimal


class EventSessionAttachmentInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    file_id: uuid.UUID


class EventSessionAttachmentRead(BaseModel):
    file_id: uuid.UUID
    original_filename: str
    mime_type: str
    size_bytes: int
    uploaded_at: datetime
