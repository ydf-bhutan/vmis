"""Save a scoped set of monthly and cumulative UPSHIFT figures for both YDF exports."""

import uuid
from calendar import monthrange
from datetime import date
from decimal import Decimal
from typing import Annotated

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, PrivateAttr, model_validator
from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert

from app.modules.audit.capture import capture
from app.modules.onboarding.services.common import WorkflowActor, emit, mutation
from app.modules.reports.models import UpshiftMonthlyReport
from app.modules.reports.yvia_period import (
    Money,
    PeriodKey,
    _organization,
    programme_organization,
)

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


async def session_evidence(
    db,
    actor: WorkflowActor,
    key: MonthKey,
    data: SessionEvidenceRequest,
    *,
    programme_detail: bool = False,
):
    period = key.period()
    await programme_organization(db, actor, period.organization_id)
    row = (
        (
            await db.execute(
                text("""
        WITH eligible AS (
          SELECT e.id FROM events e JOIN event_organizations eo ON eo.event_id=e.id
          WHERE eo.organization_id=:organization_id AND e.id=ANY(:events)
            AND e.attendance_finalized_at IS NOT NULL
            AND (e.status='COMPLETED' OR (e.status='OPEN' AND e.end_at <= now()))
            AND NOT EXISTS (SELECT 1 FROM event_organizations other
                            WHERE other.event_id=e.id AND other.organization_id<>eo.organization_id)
        ), sessions AS (
          SELECT es.* FROM event_sessions es JOIN eligible ON eligible.id=es.event_id
          WHERE es.session_date BETWEEN :date_from AND :date_to
        ), attendance AS (
          SELECT er.volunteer_user_id, p.gender, sa.attendance_status, sa.attendance_review_required
          FROM sessions es
          JOIN event_registrations er ON er.event_id=es.event_id AND er.status='REGISTERED'
          JOIN users u ON u.id=er.volunteer_user_id AND u.deleted_at IS NULL
          LEFT JOIN user_profiles p ON p.user_id=u.id
          LEFT JOIN event_session_attendance sa ON sa.event_session_id=es.id AND sa.registration_id=er.id
        )
        SELECT (SELECT count(DISTINCT event_id) FROM sessions) AS events_with_sessions,
               (SELECT coalesce(sum(service_hours),0) FROM sessions) AS training_hours,
               (SELECT count(*) FROM sessions) AS session_count,
               count(*) AS sessions_expected,
               count(*) FILTER (WHERE attendance_status='PRESENT' AND NOT attendance_review_required) AS sessions_present,
               count(DISTINCT volunteer_user_id) FILTER (WHERE attendance_status='PRESENT' AND NOT attendance_review_required) AS youth_engaged,
               count(DISTINCT volunteer_user_id) FILTER (WHERE attendance_status='PRESENT' AND NOT attendance_review_required AND gender='MALE') AS male,
               count(DISTINCT volunteer_user_id) FILTER (WHERE attendance_status='PRESENT' AND NOT attendance_review_required AND gender='FEMALE') AS female
        FROM attendance
    """),
                {**period.model_dump(), "events": data.events},
            )
        )
        .mappings()
        .one()
    )
    if row["events_with_sessions"] != len(set(data.events)):
        raise HTTPException(
            422,
            "Use activities for this Organization / Institution with finalized session attendance in the reporting month.",
        )
    response_model = ProgrammeSessionEvidence if programme_detail else SessionEvidence
    return response_model.model_validate(
        {key: row[key] for key in response_model.model_fields}
    )


async def read_upshift(db, actor: WorkflowActor, key: MonthKey) -> UpshiftReport:
    organization, role = await _organization(db, actor, key.period())
    row = await db.scalar(
        select(UpshiftMonthlyReport).where(
            UpshiftMonthlyReport.organization_id == key.organization_id,
            UpshiftMonthlyReport.month == key.month,
        )
    )
    report = UpshiftReport(
        **(row.content if row else {}),
        version=row.version if row else 0,
        organization=organization.name,
        can_edit=role == "CLUSTER_COORDINATOR",
    )
    report._source_id = row.id if row else None
    return report


async def save_upshift(
    db, actor: WorkflowActor, key: MonthKey, data: UpshiftInput
) -> UpshiftReport:
    period = key.period()
    organization, role = await _organization(db, actor, period)
    if role != "CLUSTER_COORDINATOR":
        raise HTTPException(
            403, "Only an assigned Cluster Coordinator can edit this report."
        )
    if data.linked_events:
        eligible = set(
            (
                await db.scalars(
                    text("""
            SELECT e.id FROM events e JOIN event_organizations eo ON eo.event_id=e.id
            WHERE eo.organization_id=:organization_id AND e.id=ANY(:events)
              AND (e.status='COMPLETED' OR (e.status='OPEN' AND e.end_at <= now()))
              AND (e.start_at AT TIME ZONE 'Asia/Thimphu')::date BETWEEN :date_from AND :date_to
        """),
                    {**period.model_dump(), "events": data.linked_events},
                )
            ).all()
        )
        if eligible != set(data.linked_events):
            raise HTTPException(
                422,
                "Link only completed activities for this Organization / Institution and reporting month.",
            )
    content = data.model_dump(mode="json", exclude={"version"})
    async with mutation(db):
        if data.version == 0:
            identifier = await db.scalar(
                insert(UpshiftMonthlyReport)
                .values(
                    **key.model_dump(),
                    content=content,
                    created_by_user_id=actor.user_id,
                )
                .on_conflict_do_nothing(constraint="uq_upshift_report_month")
                .returning(UpshiftMonthlyReport.id)
            )
            if identifier is None:
                raise HTTPException(
                    409, "A report already exists. Reload before saving."
                )
            row = await db.get(UpshiftMonthlyReport, identifier)
            assert row is not None
        else:
            row = await db.scalar(
                select(UpshiftMonthlyReport)
                .where(
                    UpshiftMonthlyReport.organization_id == key.organization_id,
                    UpshiftMonthlyReport.month == key.month,
                )
                .with_for_update()
            )
            if row is None or row.version != data.version:
                raise HTTPException(409, "The report changed. Reload before saving.")
            row.content = content
            row.version += 1
        await db.flush()
        await emit(
            db,
            actor,
            "upshift_monthly_report",
            row.id,
            "save",
            data={"month": key.month.isoformat()},
            recorder=capture,
        )
    report = UpshiftReport(
        **content, version=row.version, organization=organization.name, can_edit=True
    )
    report._source_id = row.id
    return report
