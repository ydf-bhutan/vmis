import uuid
from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Status = Literal["DRAFT", "DZONGKHAG_REVIEW", "ADMIN_REVIEW", "RETURNED", "APPROVED"]


NarrativeText = Annotated[
    str, Field(max_length=8000, pattern=r"^[^\x00-\x08\x0b\x0c\x0e-\x1f]*$")
]


Money = Annotated[Decimal, Field(ge=0, le=99999999999, decimal_places=2)]


class PeriodKey(BaseModel):
    model_config = ConfigDict(extra="forbid")
    organization_id: uuid.UUID
    date_from: date
    date_to: date

    @model_validator(mode="after")
    def check_period(self):
        if not 0 <= (self.date_to - self.date_from).days < 366:
            raise ValueError("Choose a reporting period of up to 366 days.")
        return self


class PeriodNarrative(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    overview: NarrativeText = ""
    achievements: NarrativeText = ""
    challenges: NarrativeText = ""
    opportunities: NarrativeText = ""
    upcoming_plans: NarrativeText = ""
    funds_raised: Money | None = None
    funds_received: Money | None = None
    expenditure: Money | None = None
    attachment_file_id: uuid.UUID | None = None


class PeriodSave(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: int = Field(ge=0)
    action: Literal["save", "submit", "forward", "return", "approve"]
    narrative: PeriodNarrative | None = None
    comment: str = Field(
        default="", max_length=2000, pattern=r"^[^\x00-\x08\x0b\x0c\x0e-\x1f]*$"
    )


class Activity(BaseModel):
    event_id: uuid.UUID
    title: str
    day: date
    location: str
    male: int
    female: int
    total: int
    partners: str
    outcomes: str
    initiative: list[str]
    annexes: list[str]
    shared: bool
    report_available: bool = True


class PeriodEvidence(BaseModel):
    organization: str
    dzongkhags: list[str]
    activities: list[Activity]
    missing_reports: int
    new_volunteers: int
    cumulative_volunteers: int
    new_coordinators: int
    cumulative_coordinators: int
    session_candidates: list["SessionCandidate"] = Field(default_factory=list)


class SessionCandidate(BaseModel):
    event_id: uuid.UUID
    title: str
    day: date


class PeriodAttachment(BaseModel):
    file_id: uuid.UUID
    filename: str
    size_bytes: int


class PeriodReport(BaseModel):
    report_id: uuid.UUID | None = None
    version: int
    status: Status
    organization: str
    prepared_by: str = ""
    submitted_on: date | None = None
    narrative: PeriodNarrative
    attachment: "PeriodAttachment | None" = None
    evidence: PeriodEvidence
    review_comment: str | None = None
    actions: list[str]


class PeriodListItem(PeriodKey):
    report_id: uuid.UUID
    organization: str
    status: Status
    attachment: PeriodAttachment | None = None
    can_delete: bool = False


class PeriodReportQuery(PeriodKey):
    report_id: uuid.UUID | None = None

    @property
    def period(self) -> PeriodKey:
        return PeriodKey(
            organization_id=self.organization_id,
            date_from=self.date_from,
            date_to=self.date_to,
        )


class SavedPeriodReportQuery(PeriodReportQuery):
    report_id: uuid.UUID
