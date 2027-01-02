"""Save a scoped set of monthly and cumulative UPSHIFT figures for both YDF exports."""

from fastapi import HTTPException
from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert

from app.modules.audit.services.capture import capture
from app.modules.onboarding.services.common import WorkflowActor, emit, mutation
from app.modules.reports.models import UpshiftMonthlyReport
from app.modules.reports.schemas.upshift import (
    MonthKey,
    ProgrammeSessionEvidence,
    SessionEvidence,
    SessionEvidenceRequest,
    UpshiftInput,
    UpshiftReport,
)
from app.modules.reports.services.yvia_evidence import (
    _organization,
    programme_organization,
)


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
