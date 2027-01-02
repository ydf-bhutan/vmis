import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class EventAttendanceQrCode(BaseModel):
    payload: str
    image_data_url: str
    pdf_data_url: str


class EventAttendanceQrs(BaseModel):
    event_id: uuid.UUID
    check_in: EventAttendanceQrCode
    check_out: EventAttendanceQrCode
    sessions: list["EventSessionQrCodes"] = Field(default_factory=list)


class EventSessionQrCodes(BaseModel):
    session_id: uuid.UUID
    session_date: date
    check_in: EventAttendanceQrCode
    check_out: EventAttendanceQrCode


class EventSessionAttendanceRead(BaseModel):
    session_id: uuid.UUID
    session_date: date
    session_order: int
    service_hours: Decimal
    attendance_status: str
    attendance_review_required: bool
    check_in_at: datetime | None
    check_out_at: datetime | None
    updated_by_user_id: uuid.UUID | None
    review_note: str | None


class EventSessionAttendanceSummaryRead(BaseModel):
    session_id: uuid.UUID
    registered_count: int
    present_count: int
    absent_count: int
    not_marked_count: int
    review_count: int


class EventAttendanceUpdateInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    action: Literal["CHECK_IN", "CHECK_OUT", "PRESENT", "ABSENT", "NOT_MARKED"]
    session_id: uuid.UUID | None = None
    note: str | None = Field(default=None, min_length=3, max_length=2000)


class EventBulkAttendanceInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    registration_ids: list[uuid.UUID] = Field(min_length=1, max_length=100)
    action: Literal["PRESENT", "ABSENT"]
    session_id: uuid.UUID | None = None


class EventBulkAttendanceRead(BaseModel):
    action: Literal["PRESENT", "ABSENT"]
    updated_count: int
    updated_ids: list[uuid.UUID]


class EventAttendanceScanInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    qr_payload: str = Field(min_length=1, max_length=500)


class EventAttendanceScanRead(BaseModel):
    event_id: uuid.UUID
    event_title: str
    action: Literal["CHECK_IN", "CHECK_OUT"]
    attendance_status: Literal["NOT_MARKED", "PRESENT", "ABSENT"]
    attendance_review_required: bool
    check_in_at: datetime | None
    check_out_at: datetime | None
    session_id: uuid.UUID | None = None
    session_date: date | None = None


class EventAttendanceStatusRead(BaseModel):
    event_id: uuid.UUID
    event_title: str
    attendance_status: Literal["NOT_MARKED", "PRESENT", "ABSENT"]
    attendance_review_required: bool
    check_in_at: datetime | None
    check_out_at: datetime | None
    session_id: uuid.UUID | None = None
    session_date: date | None = None
