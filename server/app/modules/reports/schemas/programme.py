from datetime import date, datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.modules.reports.schemas.assistant import EventStatus, Window
from app.modules.reports.schemas.report import ReportOptions
from app.shared.workflow_schemas import Input


class ProgrammeAnalyticsQuery(Window):
    organization_id: UUID | None = None
    dzongkhag_id: UUID | None = None
    event_type_id: UUID | None = None
    event_status: EventStatus | None = None
    page: int = Field(default=1, ge=1, le=10_000)
    event_order: Literal["recent", "demand", "review"] = "recent"


class ProgrammeEvent(BaseModel):
    id: UUID
    title: str
    day: date
    status: str
    capacity: int | None
    confirmed: int
    waitlisted: int
    present: int
    absent: int
    pending_review: int
    event_href: str | None = None
    attendance_href: str | None = None
    feedback_responses: int | None = None
    feedback_excerpt: str | None = None
    rating: float | None = None
    rating_responses: int = 0


class ProgrammeTrend(BaseModel):
    month: date
    events: int
    attendance: int


class ProgrammeComparison(BaseModel):
    id: UUID
    label: str
    events: int
    present: int
    absent: int


class ProgrammeQueue(BaseModel):
    label: str
    count: int
    href: str


class ProgrammeAnalytics(BaseModel):
    role: str
    options: ReportOptions
    total_events: int
    completed_events: int
    unique_volunteers: int
    verified_hours: float
    present: int
    absent: int
    pending_review: int
    active_volunteers: int | None
    new_volunteers: int | None
    trend: list[ProgrammeTrend]
    comparison: list[ProgrammeComparison]
    events: list[ProgrammeEvent]
    submissions: ProgrammeQueue | None


ReportKind = Literal[
    "YVIA_PROGRESS",
    "UPSHIFT_PROGRESS",
    "UPSHIFT_CHECK_IN",
    "ANNUAL_WORK_PLAN",
    "DISTRICT_SUMMARY",
]
RoutingMode = Literal["VIA_DZONGKHAG", "DIRECT_TO_ADMIN"]
CLUSTER_KINDS = {"YVIA_PROGRESS", "UPSHIFT_PROGRESS", "UPSHIFT_CHECK_IN"}


class ProgrammeReportCreate(Input):
    kind: ReportKind
    title: str = Field(min_length=1, max_length=200)
    date_from: date
    date_to: date
    scope_id: UUID
    file_id: UUID
    source_ids: list[UUID] = Field(default_factory=list, max_length=100)

    @model_validator(mode="after")
    def valid_period(self) -> Self:
        if self.date_from > self.date_to:
            raise ValueError("End date must be on or after the start date")
        if self.kind == "UPSHIFT_CHECK_IN" and (
            self.date_from.year,
            self.date_from.month,
        ) != (self.date_to.year, self.date_to.month):
            raise ValueError("A monthly check-in must cover one calendar month")
        if self.kind == "ANNUAL_WORK_PLAN" and self.date_from.year != self.date_to.year:
            raise ValueError("An annual work plan must cover one year")
        if self.source_ids and self.kind != "DISTRICT_SUMMARY":
            raise ValueError("Only a Dzongkhag summary can include source reports")
        if len(set(self.source_ids)) != len(self.source_ids):
            raise ValueError("Each source report may only be included once")
        return self


class ProgrammeReportRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    kind: ReportKind
    title: str
    date_from: date
    date_to: date
    organization_id: UUID | None
    dzongkhag_id: UUID | None
    scope_name: str
    status: Literal["WITH_DZONGKHAG", "WITH_ADMIN"]
    created_at: datetime
    forwarded_at: datetime | None
    forwarded_in_id: UUID | None


class RoutingUpdate(Input):
    mode: RoutingMode
    version: int = Field(ge=0)


class ReportScopeOption(BaseModel):
    id: UUID
    name: str


class ReportSubmissionOptions(BaseModel):
    organizations: list[ReportScopeOption]
    dzongkhags: list[ReportScopeOption]
    routing: RoutingMode
