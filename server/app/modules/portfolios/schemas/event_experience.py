import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel


class EventExperience(BaseModel):
    event_id: uuid.UUID
    title: str
    start_at: datetime | None
    timezone_name: str
    event_status: str
    registration_status: str | None = None
    attendance_status: str | None = None
    attendance_review_required: bool = False
    contribution_status: str | None = None
    event_creator: bool = False
    hours_status: str | None = None
    verified_hours: Decimal | None = None
