import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field


class ReportFilters(BaseModel):
    period: str = "monthly"
    date_from: date | None = None
    date_to: date | None = None
    organization_id: uuid.UUID | None = None
    dzongkhag_id: uuid.UUID | None = None
    event_type_id: uuid.UUID | None = None
    event_status: str | None = None


class Metric(BaseModel):
    key: str
    label: str
    value: float
    unit: str = "count"
    detail_href: str | None = None


class TrendPoint(BaseModel):
    period: str
    registrations: int = 0
    participation: int = 0
    events: int = 0


class BreakdownPoint(BaseModel):
    label: str
    value: float


class StatusBreakdownPoint(BaseModel):
    label: str
    draft: int = 0
    submitted: int = 0
    returned: int = 0
    approved: int = 0


class ReportOption(BaseModel):
    id: uuid.UUID
    label: str


class RecentEvent(BaseModel):
    id: uuid.UUID
    title: str
    completed_at: datetime | None
    registrations: int
    attendance: int


class AttentionItem(BaseModel):
    key: str
    label: str
    count: int
    href: str


class ReportOptions(BaseModel):
    organizations: list[ReportOption]
    dzongkhags: list[ReportOption]
    event_types: list[ReportOption]


class ReportsOverview(BaseModel):
    filters: ReportFilters
    metrics: list[Metric]
    trends: list[TrendPoint]
    volunteer_distribution: list[BreakdownPoint]
    events_by_category: list[BreakdownPoint]
    top_organizations: list[BreakdownPoint]
    top_dzongkhags: list[BreakdownPoint]
    event_statuses: list[BreakdownPoint]
    report_statuses: list[BreakdownPoint]
    reports_by_organization: list[BreakdownPoint]
    report_status_by_organization: list[StatusBreakdownPoint]
    reports_by_dzongkhag: list[BreakdownPoint]
    submission_trends: list[TrendPoint]
    participation_frequency: list[BreakdownPoint]
    recent_completed_events: list[RecentEvent]
    attention: list[AttentionItem]
    options: ReportOptions


class ReportRow(BaseModel):
    id: uuid.UUID
    report_id: uuid.UUID | None = None
    primary: str
    secondary: str | None = None
    status: str | None = None
    values: dict[str, float | int | str | None]
    actions: list[str] = Field(default_factory=list)


class ReportTransitionInput(BaseModel):
    action: Literal["FORWARD", "RETURN", "APPROVE", "RESUBMIT"]
    comment: str | None = Field(default=None, max_length=2000)


class ReportTransitionRead(BaseModel):
    id: uuid.UUID
    status: str
    workflow_stage: str


class ReportRows(BaseModel):
    columns: list[str]
    rows: list[ReportRow]
