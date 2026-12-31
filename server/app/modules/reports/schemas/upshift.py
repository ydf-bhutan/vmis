import uuid
from calendar import monthrange
from datetime import date
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, PrivateAttr, model_validator

from app.modules.reports.schemas.yvia_period import Money, PeriodKey

Count = Annotated[int, Field(ge=0, le=1000000)]


Hours = Annotated[Decimal, Field(ge=0, le=1000000, decimal_places=2)]


Text = Annotated[
    str, Field(max_length=1200, pattern=r"^[^\x00-\x08\x0b\x0c\x0e-\x1f]*$")
]


class MonthKey(BaseModel):
    model_config = ConfigDict(extra="forbid")
    organization_id: uuid.UUID
    month: date

    @model_validator(mode="after")
    def first_day(self):
        if self.month.day != 1:
            raise ValueError("Choose a reporting month.")
        return self

    def period(self) -> PeriodKey:
        return PeriodKey(
            organization_id=self.organization_id,
            date_from=self.month,
            date_to=self.month.replace(
                day=monthrange(self.month.year, self.month.month)[1]
            ),
        )


class CountBreakdown(BaseModel):
    model_config = ConfigDict(extra="forbid")
    male: Count | None = None
    female: Count | None = None
    other: Count | None = None

    @property
    def total(self) -> int | None:
        if self.male is None or self.female is None:
            return None
        return self.male + self.female + (self.other or 0)


class Project(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=100, pattern=r"^[^\x00-\x1f]*$")
    problem: Text
    solution: Text
    stage: str = Field(min_length=1, max_length=80, pattern=r"^[^\x00-\x1f]*$")


class UpshiftInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    version: int = Field(default=0, ge=0)
    focal_person: Text = ""
    district: Text = ""
    activities: Text = ""
    problem: Text = ""
    proposed_solutions: Text = ""
    innovation: Text = ""
    impact: Text = ""
    community_partners: Text = ""
    school_partners: Text = ""
    sustainability: Text = ""
    challenges: Text = ""
    lessons: Text = ""
    expected_results: Text = ""
    evidence_links: Text = ""
    stories: Text = ""
    photo_links: Text = ""
    modules: Text = ""
    skills_design: Text = ""
    skills_prototyping: Text = ""
    skills_teamwork: Text = ""
    facilitators: Text = ""
    technical_support: Text = ""
    material_support: Text = ""
    support_requested: Text = ""
    spotlight_team: Text = ""
    spotlight_highlight: Text = ""
    spotlight_skill: Text = ""
    monthly_engaged: CountBreakdown = Field(default_factory=CountBreakdown)
    cumulative_reached: CountBreakdown = Field(default_factory=CountBreakdown)
    cumulative_trained: CountBreakdown = Field(default_factory=CountBreakdown)
    task_team: CountBreakdown = Field(default_factory=CountBreakdown)
    educators_reached: CountBreakdown = Field(default_factory=CountBreakdown)
    educators_trained: CountBreakdown = Field(default_factory=CountBreakdown)
    innovation_groups: Count | None = None
    sessions_present: Count | None = None
    sessions_expected: Count | None = None
    training_hours: Hours | None = None
    cumulative_learning_hours: Hours | None = None
    cumulative_solutions: Count | None = None
    funds_this_month: Money | None = None
    budget_received: Money | None = None
    budget_used: Money | None = None
    projects: list[Project] = Field(default_factory=list, max_length=40)
    linked_events: list[uuid.UUID] = Field(default_factory=list, max_length=20)

    @model_validator(mode="after")
    def consistent_counts(self):
        if (
            self.sessions_present is not None
            and self.sessions_expected is not None
            and self.sessions_present > self.sessions_expected
        ):
            raise ValueError("Attended session places cannot exceed expected places.")
        for trained, reached in (
            (self.cumulative_trained, self.cumulative_reached),
            (self.educators_trained, self.educators_reached),
        ):
            if (
                trained.total is not None
                and reached.total is not None
                and trained.total > reached.total
            ):
                raise ValueError(
                    "Cumulative trained counts cannot exceed cumulative reach."
                )
        if len(set(self.linked_events)) != len(self.linked_events):
            raise ValueError("Link each activity once.")
        return self


class UpshiftReport(UpshiftInput):
    _source_id: uuid.UUID | None = PrivateAttr(default=None)
    organization: str
    can_edit: bool


class SessionEvidenceRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    events: list[uuid.UUID] = Field(min_length=1, max_length=20)


class SessionEvidence(BaseModel):
    sessions_present: int
    sessions_expected: int
    training_hours: Decimal


class ProgrammeSessionEvidence(SessionEvidence):
    youth_engaged: int
    male: int
    female: int
    session_count: int
