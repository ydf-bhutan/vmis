import uuid

from fastapi import HTTPException
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.coordinators.services.scope import area_descendants, organization_scope
from app.modules.events.services.report_export import _plain
from app.modules.onboarding.services.common import WorkflowActor
from app.modules.organizations.models import Organization
from app.modules.reports.schemas.yvia_period import (
    Activity,
    PeriodEvidence,
    PeriodKey,
    SessionCandidate,
)


def _role(actor: WorkflowActor) -> str:
    for role in ("ADMIN", "DZONGKHAG_COORDINATOR", "CLUSTER_COORDINATOR"):
        if role in actor.roles:
            return role
    raise HTTPException(403, "An active reporting role is required.")


def _organizations(actor: WorkflowActor):
    actor.require("reports.read")
    role = _role(actor)
    statement = select(Organization)
    if role == "CLUSTER_COORDINATOR":
        statement = statement.where(
            Organization.id.in_(organization_scope(actor.user_id))
        )
    elif role == "DZONGKHAG_COORDINATOR":
        statement = statement.where(
            Organization.location_id.in_(area_descendants(actor.user_id))
        )
    return statement, role


async def _organization(db, actor: WorkflowActor, key: PeriodKey):
    statement, role = _organizations(actor)
    organization = await db.scalar(
        statement.where(Organization.id == key.organization_id)
    )
    if organization is None:
        raise HTTPException(404, "Organization / Institution unavailable.")
    return organization, role


_EVENTS = text("""
    SELECT e.id AS event_id, e.title, (e.start_at AT TIME ZONE 'Asia/Thimphu')::date AS day,
      coalesce(nullif(e.venue_name, ''), e.address, '') AS location,
      rep.id AS report_id, rep.activity_partners, rep.activity_key_outcomes,
      rep.initiative_name, rep.initiative_objective, rep.initiative_outcome,
      rep.initiative_value_addition, rep.initiative_status, rep.initiative_ydf_alignment,
      rep.testimonials, rep.media_links,
      ARRAY(SELECT f.original_filename FROM event_report_files arf
            JOIN files f ON f.id=arf.file_id
            WHERE arf.report_id=rep.id AND f.deleted_at IS NULL ORDER BY f.id) AS filenames,
      ARRAY(SELECT l.name FROM event_reporting_dzongkhags ed JOIN locations l ON l.id=ed.dzongkhag_id
            WHERE ed.event_id=e.id ORDER BY l.name) AS dzongkhags,
      (SELECT count(*) > 1 FROM event_organizations eo WHERE eo.event_id=e.id) AS shared,
      att.total, att.male, att.female
    FROM event_organizations affiliation
    JOIN events e ON e.id=affiliation.event_id
    LEFT JOIN event_reports rep ON rep.event_id=e.id AND rep.status IN ('SUBMITTED','APPROVED')
    LEFT JOIN LATERAL (
      SELECT count(*) AS total, count(*) FILTER (WHERE p.gender='MALE') AS male,
             count(*) FILTER (WHERE p.gender='FEMALE') AS female
      FROM event_registrations er
      JOIN users u ON u.id=er.volunteer_user_id
      LEFT JOIN user_profiles p ON p.user_id=u.id
      WHERE er.event_id=e.id AND er.status='REGISTERED' AND er.attendance_status='PRESENT'
        AND (NOT er.attendance_review_required OR er.attendance_review_resolved)
        AND u.deleted_at IS NULL
    ) att ON true
    WHERE affiliation.organization_id=:organization_id
      AND (e.status='COMPLETED' OR (e.status='OPEN' AND e.end_at <= now()))
      AND (e.start_at AT TIME ZONE 'Asia/Thimphu')::date BETWEEN :date_from AND :date_to
    ORDER BY e.start_at,e.id
    LIMIT 501
""")


_REGISTRATIONS = text("""
    WITH volunteer_starts AS (
      SELECT m.user_id, min(greatest(m.joined_at, u.volunteer_enrolled_at)) AS first_at
      FROM organization_memberships m JOIN users u ON u.id=m.user_id
      WHERE m.organization_id=:organization_id AND m.joined_at IS NOT NULL
        AND u.volunteer_enrolled_at IS NOT NULL AND u.deleted_at IS NULL
        AND (m.left_at IS NULL OR m.left_at > greatest(m.joined_at, u.volunteer_enrolled_at))
      GROUP BY m.user_id
    ), coordinator_starts AS (
      SELECT a.user_id, min(a.started_at) AS first_at
      FROM organization_coordinator_assignments a JOIN users u ON u.id=a.user_id
      WHERE a.organization_id=:organization_id AND u.deleted_at IS NULL GROUP BY a.user_id
    )
    SELECT
      (SELECT count(*) FROM volunteer_starts WHERE (first_at AT TIME ZONE 'Asia/Thimphu')::date BETWEEN :date_from AND :date_to) AS new_volunteers,
      (SELECT count(*) FROM volunteer_starts WHERE (first_at AT TIME ZONE 'Asia/Thimphu')::date <= :date_to) AS cumulative_volunteers,
      (SELECT count(*) FROM coordinator_starts WHERE (first_at AT TIME ZONE 'Asia/Thimphu')::date BETWEEN :date_from AND :date_to) AS new_coordinators,
      (SELECT count(*) FROM coordinator_starts WHERE (first_at AT TIME ZONE 'Asia/Thimphu')::date <= :date_to) AS cumulative_coordinators
""")


async def evidence(
    db: AsyncSession, key: PeriodKey, name: str, *, include_unreported: bool = False
) -> PeriodEvidence:
    params = key.model_dump()
    rows = (await db.execute(_EVENTS, params)).mappings().all()
    if len(rows) > 500:
        raise HTTPException(
            422,
            "This period contains more than 500 activities. Choose a shorter period.",
        )
    totals = (await db.execute(_REGISTRATIONS, params)).mappings().one()
    activities = []
    for row in rows:
        if row["report_id"] is None and not include_unreported:
            continue
        activities.append(
            Activity(
                event_id=row["event_id"],
                title=row["title"],
                day=row["day"],
                location=row["location"],
                male=row["male"],
                female=row["female"],
                total=row["total"],
                shared=row["shared"],
                report_available=row["report_id"] is not None,
                partners=_plain(row["activity_partners"]),
                outcomes=_plain(row["activity_key_outcomes"]),
                initiative=[
                    _plain(row[field])
                    for field in (
                        "initiative_name",
                        "initiative_objective",
                        "initiative_outcome",
                        "initiative_value_addition",
                        "initiative_status",
                        "initiative_ydf_alignment",
                    )
                ],
                annexes=[
                    *row["filenames"],
                    *filter(
                        None, [_plain(row["testimonials"]), _plain(row["media_links"])]
                    ),
                ],
            )
        )
    return PeriodEvidence(
        organization=name,
        dzongkhags=sorted({name for row in rows for name in row["dzongkhags"]}),
        activities=activities,
        missing_reports=sum(row["report_id"] is None for row in rows),
        **totals,
    )


async def read_period_evidence(
    db, actor: WorkflowActor, key: PeriodKey
) -> PeriodEvidence:
    organization = await programme_organization(db, actor, key.organization_id)
    result = await evidence(db, key, organization.name, include_unreported=True)
    rows = await db.execute(
        text("""
        SELECT e.id AS event_id, e.title,
               min(s.session_date) AS day
        FROM events e
        JOIN event_organizations eo ON eo.event_id=e.id
        JOIN event_sessions s ON s.event_id=e.id
        WHERE eo.organization_id=:organization_id
          AND s.session_date BETWEEN :date_from AND :date_to
          AND e.attendance_finalized_at IS NOT NULL
          AND (e.status='COMPLETED' OR (e.status='OPEN' AND e.end_at <= now()))
          AND NOT EXISTS (SELECT 1 FROM event_organizations other
                          WHERE other.event_id=e.id AND other.organization_id<>eo.organization_id)
        GROUP BY e.id
        ORDER BY day, e.id
        LIMIT 501
    """),
        key.model_dump(),
    )
    result.session_candidates = [SessionCandidate(**row) for row in rows.mappings()]
    if len(result.session_candidates) > 500:
        raise HTTPException(422, "Choose a shorter period to view session evidence.")
    return result


def programme_organizations(actor: WorkflowActor):
    actor.require("reports.read")
    statement = select(Organization).where(Organization.status == "ACTIVE")
    if _role(actor) != "ADMIN":
        statement = statement.where(
            Organization.id.in_(organization_scope(actor.user_id))
            | Organization.location_id.in_(area_descendants(actor.user_id))
        )
    return statement


async def programme_organization(db, actor: WorkflowActor, organization_id: uuid.UUID):
    organization = await db.scalar(
        programme_organizations(actor).where(Organization.id == organization_id)
    )
    if organization is None:
        raise HTTPException(404, "Organization / Institution unavailable.")
    return organization
