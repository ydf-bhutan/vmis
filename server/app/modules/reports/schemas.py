import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class ReportFilters(BaseModel):
    period: str = "monthly"
    date_from: date | None = None
    date_to: date | None = None
    organization_id: uuid.UUID | None = None
    dzongkhag_id: uuid.UUID | None = None
    event_type_id: uuid.UUID | None = None
    event_status: str | None = None
    gender: Literal["MALE", "FEMALE", "OTHER", "PREFER_NOT_TO_SAY"] | None = None
    volunteer_status: (
        Literal["PENDING", "ACTIVE", "SUSPENDED", "DEACTIVATED"] | None
    ) = None
    organization_type_id: uuid.UUID | None = None
    report_status: Literal["DRAFT", "SUBMITTED", "RETURNED", "APPROVED"] | None = None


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


class AchievementTrendPoint(BaseModel):
    period: str
    skills: int = 0
    achievements: int = 0


class GenderTrendPoint(BaseModel):
    period: str
    male: int = 0
    female: int = 0


class VolunteerTrendPoint(BaseModel):
    period: str
    volunteers: int = 0


class TopVolunteerPoint(BaseModel):
    name: str
    events: int = 0


class EventGenderPoint(BaseModel):
    label: str
    male: int = 0
    female: int = 0


class BreakdownPoint(BaseModel):
    label: str
    value: float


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
    organization_types: list[ReportOption] = Field(default_factory=list)


class ReportsOverview(BaseModel):
    filters: ReportFilters
    metrics: list[Metric]
    volunteer_growth_trends: list[VolunteerTrendPoint] = Field(default_factory=list)
    top_volunteers: list[TopVolunteerPoint] = Field(default_factory=list)
    trends: list[TrendPoint]
    events_by_category: list[BreakdownPoint]
    top_organizations: list[BreakdownPoint]
    school_attendance_rates: list[BreakdownPoint] = Field(default_factory=list)
    top_dzongkhags: list[BreakdownPoint]
    reports_by_organization: list[BreakdownPoint]
    reports_by_dzongkhag: list[BreakdownPoint]
    submission_trends: list[TrendPoint]
    participation_frequency: list[BreakdownPoint]
    participation_by_gender: list[BreakdownPoint] = Field(default_factory=list)
    volunteers_by_gender: list[BreakdownPoint] = Field(default_factory=list)
    gender_participation_trends: list[GenderTrendPoint] = Field(default_factory=list)
    event_participation_by_gender: list[EventGenderPoint] = Field(default_factory=list)
    verified_achievements: list[BreakdownPoint] = Field(default_factory=list)
    verified_achievement_trends: list[AchievementTrendPoint] = Field(
        default_factory=list
    )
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
    submitted_at: datetime | None = None
    action: Literal["FORWARD", "RETURN", "APPROVE", "RESUBMIT"]
    comment: str | None = Field(default=None, max_length=2000)


class ReportTransitionRead(BaseModel):
    id: uuid.UUID
    status: str
    workflow_stage: str


class ReportRows(BaseModel):
    columns: list[str]
    rows: list[ReportRow]


class ConsolidatedStats(BaseModel):
    relevant_events: int = 0
    reporting_schools: int = 0
    unique_participants: int = 0
    verified_attendance: int = 0
    source_reports: int = 0


class ConsolidatedSource(BaseModel):
    report_id: uuid.UUID
    event_id: uuid.UUID
    event_title: str
    organization: str = ""
    event_date: str
    verified_participants: int = 0
    status: str


class ConsolidatedReportInput(BaseModel):
    dzongkhag_id: uuid.UUID
    title: str = Field(min_length=1, max_length=200)
    date_from: date
    date_to: date
    activities: str = Field(default="", max_length=20000)
    achievements: str = Field(default="", max_length=20000)
    challenges: str = Field(default="", max_length=20000)
    recommendations: str = Field(default="", max_length=20000)
    remarks: str = Field(default="", max_length=20000)
    workflow_action: Literal["SAVE_DRAFT", "SUBMIT"] = "SAVE_DRAFT"


class ConsolidatedReportRead(BaseModel):
    id: uuid.UUID
    dzongkhag_id: uuid.UUID
    dzongkhag_name: str = ""
    title: str
    date_from: date
    date_to: date
    activities: str
    achievements: str
    challenges: str
    recommendations: str
    remarks: str
    status: str
    review_comment: str | None = None
    submitted_at: datetime | None = None
    stats: ConsolidatedStats
    sources: list[ConsolidatedSource]


class ConsolidatedPreview(BaseModel):
    dzongkhag_id: uuid.UUID
    dzongkhag_name: str = ""
    date_from: date
    date_to: date
    existing_id: uuid.UUID | None = None
    status: str | None = None
    review_comment: str | None = None
    title: str = ""
    activities: str = ""
    achievements: str = ""
    challenges: str = ""
    recommendations: str = ""
    remarks: str = ""
    stats: ConsolidatedStats
    sources: list[ConsolidatedSource]


class ConsolidatedTransitionInput(BaseModel):
    action: Literal["APPROVE", "RETURN"]
    comment: str | None = Field(default=None, max_length=2000)


class SystemReportInput(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    period: Literal["daily", "weekly", "monthly", "yearly"]
    date_from: date
    date_to: date
    conclusions: str = Field(default="", max_length=20000)


class PdfExportInput(BaseModel):
    """A PDF the browser is about to build from data it already holds."""

    kind: Literal["overview", "system"]
    report_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def require_matching_report(self) -> "PdfExportInput":
        if (self.kind == "system") != (self.report_id is not None):
            raise ValueError("Provide report_id only for a system report")
        return self


class SystemReportListItem(BaseModel):
    id: uuid.UUID
    title: str
    period: str
    date_from: date
    date_to: date
    conclusions: str
    generated_at: datetime
    updated_at: datetime


class SystemReportRead(SystemReportListItem):
    snapshot: ReportsOverview
