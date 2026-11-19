import uuid
from dataclasses import dataclass
from typing import Any, Literal

from sqlalchemy import Date, Uuid, bindparam, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import BindParameter, TextClause

from app.modules.reports.schemas import (
    AttentionItem,
    BreakdownPoint,
    Metric,
    RecentEvent,
    ReportFilters,
    ReportOption,
    ReportOptions,
    ReportRow,
    ReportsOverview,
    StatusBreakdownPoint,
    TrendPoint,
)
from app.shared import PaginationMeta, PaginationParams


@dataclass(frozen=True)
class ReportScope:
    user_id: uuid.UUID
    role: Literal["ADMIN", "DZONGKHAG_COORDINATOR", "CLUSTER_COORDINATOR"]


def _params(filters: ReportFilters, scope: ReportScope) -> dict:
    return {
        "date_from": filters.date_from,
        "date_to": filters.date_to,
        "organization_id": filters.organization_id,
        "dzongkhag_id": filters.dzongkhag_id,
        "event_type_id": filters.event_type_id,
        "event_status": filters.event_status,
        "scope_user_id": scope.user_id,
        "scope_role": scope.role,
    }


def _statement(sql: str) -> TextClause:
    statement = text(sql)
    typed: list[BindParameter[Any]] = []
    if ":date_from" in sql:
        typed.append(bindparam("date_from", type_=Date()))
    if ":date_to" in sql:
        typed.append(bindparam("date_to", type_=Date()))
    if ":organization_id" in sql:
        typed.append(bindparam("organization_id", type_=Uuid()))
    if ":dzongkhag_id" in sql:
        typed.append(bindparam("dzongkhag_id", type_=Uuid()))
    if ":event_type_id" in sql:
        typed.append(bindparam("event_type_id", type_=Uuid()))
    if ":scope_user_id" in sql:
        typed.append(bindparam("scope_user_id", type_=Uuid()))
    return statement.bindparams(*typed)


async def _one(db: AsyncSession, sql: str, params: dict) -> dict:
    return dict((await db.execute(_statement(sql), params)).mappings().one())


async def _all(db: AsyncSession, sql: str, params: dict) -> list[dict]:
    return [dict(row) for row in (await db.execute(_statement(sql), params)).mappings()]


EVENT_SCOPE = """
  (:date_from IS NULL OR e.start_at::date >= :date_from)
  AND (:date_to IS NULL OR e.start_at::date <= :date_to)
  AND (:organization_id IS NULL OR EXISTS (
    SELECT 1 FROM event_organizations eo
    WHERE eo.event_id = e.id AND eo.organization_id = :organization_id
  ))
  AND (:dzongkhag_id IS NULL OR EXISTS (
    SELECT 1 FROM event_dzongkhags ed
    WHERE ed.event_id = e.id AND ed.dzongkhag_id = :dzongkhag_id
  ))
  AND (:event_type_id IS NULL OR e.event_type_id = :event_type_id)
  AND (:event_status IS NULL OR e.status = :event_status)
  AND (
    :scope_role = 'ADMIN'
    OR (
      :scope_role = 'CLUSTER_COORDINATOR'
      AND EXISTS (
        SELECT 1 FROM event_organizations scope_eo
        JOIN organization_coordinator_assignments scope_oca
          ON scope_oca.organization_id = scope_eo.organization_id
        WHERE scope_eo.event_id = e.id
          AND scope_oca.user_id = :scope_user_id
          AND scope_oca.is_active
      )
    )
    OR (
      :scope_role = 'DZONGKHAG_COORDINATOR'
      AND EXISTS (
        SELECT 1 FROM event_dzongkhags scope_ed
        JOIN administrative_area_coordinator_assignments scope_aca
          ON scope_aca.administrative_area_id = scope_ed.dzongkhag_id
        WHERE scope_ed.event_id = e.id
          AND scope_aca.user_id = :scope_user_id
          AND scope_aca.is_active
      )
    )
  )
"""


def attendance_rate(attendance: int, registrations: int) -> float:
    if registrations <= 0:
        return 0
    return round(min(attendance, registrations) * 100 / registrations, 1)


def search_pattern(value: str | None) -> str:
    escaped = (
        (value or "").replace("\\", "\\\\").replace("%", r"\%").replace("_", r"\_")
    )
    return f"%{escaped}%"


async def overview(
    db: AsyncSession, filters: ReportFilters, scope: ReportScope
) -> ReportsOverview:
    params = _params(filters, scope)
    summary = await _one(
        db,
        f"""
        WITH scoped_events AS (SELECT e.* FROM events e WHERE {EVENT_SCOPE}),
        volunteers AS (
          SELECT DISTINCT u.id, u.status, u.created_at
          FROM users u JOIN user_roles ur ON ur.user_id=u.id
          JOIN roles r ON r.id=ur.role_id
          WHERE r.code='VOLUNTEER' AND r.is_active AND u.deleted_at IS NULL
            AND (ur.expires_at IS NULL OR ur.expires_at > now())
            AND (:scope_role = 'ADMIN' OR EXISTS (
              SELECT 1 FROM event_registrations scoped_er
              WHERE scoped_er.volunteer_user_id = u.id
                AND scoped_er.event_id IN (SELECT id FROM scoped_events)
            ))
        ),
        registrations AS (
          SELECT er.* FROM event_registrations er
          JOIN scoped_events e ON e.id=er.event_id WHERE er.status='REGISTERED'
        )
        SELECT
          (SELECT count(*) FROM volunteers) total_volunteers,
          (SELECT count(*) FROM volunteers WHERE status='ACTIVE') active_volunteers,
          (SELECT count(*) FROM volunteers WHERE status<>'ACTIVE') inactive_volunteers,
          (SELECT count(*) FROM volunteers WHERE (:date_from IS NULL OR created_at::date >= :date_from)
             AND (:date_to IS NULL OR created_at::date <= :date_to)) new_volunteers,
          (SELECT count(DISTINCT a.user_id) FROM organization_coordinator_assignments a
            WHERE a.is_active AND (
              :scope_role = 'ADMIN'
              OR (:scope_role = 'CLUSTER_COORDINATOR' AND a.user_id = :scope_user_id)
              OR (:scope_role = 'DZONGKHAG_COORDINATOR' AND EXISTS (
                SELECT 1 FROM event_organizations eo
                JOIN event_dzongkhags ed ON ed.event_id = eo.event_id
                JOIN administrative_area_coordinator_assignments aca
                  ON aca.administrative_area_id = ed.dzongkhag_id
                WHERE eo.organization_id = a.organization_id
                  AND aca.user_id = :scope_user_id AND aca.is_active
              ))
            )) school_coordinators,
          (SELECT count(DISTINCT a.user_id) FROM administrative_area_coordinator_assignments a
            WHERE a.is_active AND (
              :scope_role = 'ADMIN'
              OR (:scope_role = 'DZONGKHAG_COORDINATOR' AND a.user_id = :scope_user_id)
              OR (:scope_role = 'CLUSTER_COORDINATOR' AND EXISTS (
                SELECT 1 FROM event_dzongkhags ed
                JOIN event_organizations eo ON eo.event_id = ed.event_id
                JOIN organization_coordinator_assignments oca
                  ON oca.organization_id = eo.organization_id
                WHERE ed.dzongkhag_id = a.administrative_area_id
                  AND oca.user_id = :scope_user_id AND oca.is_active
              ))
            )) dzongkhag_coordinators,
          (SELECT count(*) FROM organizations WHERE status='ACTIVE') organizations,
          (SELECT count(DISTINCT administrative_area_id) FROM administrative_area_coordinator_assignments WHERE is_active) dzongkhags,
          (SELECT count(*) FROM scoped_events WHERE status='OPEN' AND start_at > now()) upcoming_events,
          (SELECT count(*) FROM scoped_events WHERE status='OPEN' AND start_at <= now() AND end_at >= now()) ongoing_events,
          (SELECT count(*) FROM scoped_events WHERE status='COMPLETED') completed_events,
          (SELECT count(*) FROM scoped_events WHERE status='CANCELLED') cancelled_events,
          (SELECT count(*) FROM scoped_events WHERE approval_status='PENDING') pending_events,
          (SELECT count(*) FROM scoped_events) total_events,
          (SELECT count(*) FROM event_reports rep JOIN scoped_events e ON e.id=rep.event_id
            WHERE (:date_from IS NULL OR rep.submitted_at::date >= :date_from)
              AND (:date_to IS NULL OR rep.submitted_at::date <= :date_to)
              AND rep.status <> 'DRAFT') submitted_reports,
          (SELECT count(*) FROM event_reports rep JOIN scoped_events e ON e.id=rep.event_id
            WHERE rep.status='SUBMITTED' AND (
              (:scope_role='ADMIN' AND rep.workflow_stage='ADMIN_REVIEW')
              OR (:scope_role='DZONGKHAG_COORDINATOR' AND rep.workflow_stage='DZONGKHAG_REVIEW')
              OR (:scope_role='CLUSTER_COORDINATOR')
            )) pending_reports,
          (SELECT count(*) FROM event_reports rep JOIN scoped_events e ON e.id=rep.event_id
            WHERE rep.status='APPROVED') approved_reports,
          (SELECT count(*) FROM event_reports rep JOIN scoped_events e ON e.id=rep.event_id
            WHERE rep.status='RETURNED') returned_reports,
          (SELECT count(*) FROM event_reports rep JOIN scoped_events e ON e.id=rep.event_id
            WHERE rep.status='DRAFT') draft_reports,
          (SELECT count(*) FROM registrations) registrations,
          (SELECT count(*) FROM registrations WHERE attendance_status='PRESENT') attendance,
          (SELECT count(DISTINCT volunteer_user_id) FROM registrations
            WHERE attendance_status='PRESENT') unique_participants,
          (SELECT count(*) FROM registrations WHERE attendance_review_required AND NOT attendance_review_resolved) pending_attendance
        """,
        params,
    )
    registrations = int(summary["registrations"])
    attendance = int(summary["attendance"])
    rate = attendance_rate(attendance, registrations)
    metric_defs = [
        (
            "total_volunteers",
            "Registered volunteers",
            "count",
            "/dashboard/reports/volunteers",
        ),
        (
            "active_volunteers",
            "Active volunteers",
            "count",
            "/dashboard/reports/volunteers",
        ),
        (
            "inactive_volunteers",
            "Inactive volunteers",
            "count",
            "/dashboard/reports/volunteers",
        ),
        ("new_volunteers", "New volunteers", "count", "/dashboard/reports/volunteers"),
        (
            "school_coordinators",
            "School/Cluster coordinators",
            "count",
            "/dashboard/reports/coordinators",
        ),
        (
            "dzongkhag_coordinators",
            "Dzongkhag coordinators",
            "count",
            "/dashboard/reports/coordinators",
        ),
        (
            "organizations",
            "Organizations / Institutions",
            "count",
            "/dashboard/reports/institutions",
        ),
        (
            "dzongkhags",
            "Participating Dzongkhags",
            "count",
            "/dashboard/reports/institutions",
        ),
        ("upcoming_events", "Upcoming events", "count", "/dashboard/reports/events"),
        ("total_events", "Total events", "count", "/dashboard/reports/events"),
        ("ongoing_events", "Ongoing events", "count", "/dashboard/reports/events"),
        ("completed_events", "Completed events", "count", "/dashboard/reports/events"),
        ("cancelled_events", "Cancelled events", "count", "/dashboard/reports/events"),
        (
            "pending_events",
            "Events pending approval",
            "count",
            "/dashboard/reports/events",
        ),
        ("registrations", "Event registrations", "count", "/dashboard/reports/events"),
        ("attendance", "Actual participation", "count", "/dashboard/reports/events"),
        (
            "unique_participants",
            "Unique participating volunteers",
            "count",
            "/dashboard/reports/volunteers",
        ),
        (
            "submitted_reports",
            "Submitted reports",
            "count",
            "/dashboard/reports/submissions",
        ),
        (
            "pending_reports",
            "Pending reports",
            "count",
            "/dashboard/reports/submissions",
        ),
        (
            "approved_reports",
            "Approved reports",
            "count",
            "/dashboard/reports/submissions",
        ),
        (
            "returned_reports",
            "Returned reports",
            "count",
            "/dashboard/reports/submissions",
        ),
        ("draft_reports", "Draft reports", "count", "/dashboard/reports/mine"),
        ("attendance_rate", "Attendance rate", "percent", "/dashboard/reports/events"),
    ]
    values = {**summary, "attendance_rate": rate}
    metrics = [
        Metric(key=k, label=l, value=float(values[k]), unit=u, detail_href=h)
        for k, l, u, h in metric_defs
    ]

    bucket = {
        "daily": ("hour", "1 hour", "HH24:00"),
        "weekly": ("day", "1 day", "Dy DD"),
        "monthly": ("day", "1 day", "DD Mon"),
        "yearly": ("month", "1 month", "Mon"),
    }[filters.period]
    unit, interval, label_format = bucket
    trends = await _all(
        db,
        f"""
        WITH buckets AS (SELECT generate_series(
          date_trunc('{unit}', coalesce(CAST(:date_from AS timestamp), current_date::timestamp)),
          date_trunc('{unit}', coalesce(CAST(:date_to AS timestamp), current_date::timestamp))
            + CASE WHEN '{unit}' = 'hour' THEN interval '23 hours' ELSE interval '0' END,
          interval '{interval}') AS bucket_start),
        scoped_events AS (SELECT e.* FROM events e WHERE {EVENT_SCOPE})
        SELECT to_char(b.bucket_start,'{label_format}') period,
          (SELECT count(*) FROM event_registrations er JOIN scoped_events e ON e.id=er.event_id
            WHERE er.status='REGISTERED' AND date_trunc('{unit}',e.start_at)=b.bucket_start) registrations,
          (SELECT count(DISTINCT er.volunteer_user_id) FROM event_registrations er JOIN scoped_events e ON e.id=er.event_id
            WHERE er.status='REGISTERED' AND er.attendance_status='PRESENT' AND date_trunc('{unit}',e.start_at)=b.bucket_start) participation,
          (SELECT count(*) FROM scoped_events e WHERE date_trunc('{unit}',e.start_at)=b.bucket_start) events
        FROM buckets b ORDER BY b.bucket_start
        """,
        params,
    )
    categories = await _all(
        db,
        f"""SELECT et.name label,count(*) value FROM events e JOIN event_types et ON et.id=e.event_type_id WHERE {EVENT_SCOPE} GROUP BY et.id,et.name ORDER BY value DESC,et.name LIMIT 10""",
        params,
    )
    distributions = await _all(
        db,
        f"""SELECT coalesce(l.name,'Not provided') label,count(DISTINCT u.id) value FROM users u JOIN user_roles ur ON ur.user_id=u.id JOIN roles r ON r.id=ur.role_id LEFT JOIN user_profiles up ON up.user_id=u.id LEFT JOIN locations l ON l.id=up.current_location_id WHERE r.code='VOLUNTEER' AND u.deleted_at IS NULL AND (:scope_role='ADMIN' OR EXISTS (SELECT 1 FROM event_registrations scoped_er JOIN events e ON e.id=scoped_er.event_id WHERE scoped_er.volunteer_user_id=u.id AND {EVENT_SCOPE})) GROUP BY l.name ORDER BY value DESC,label LIMIT 12""",
        params,
    )
    top_orgs = await _all(
        db,
        f"""SELECT o.name label,count(DISTINCT er.volunteer_user_id) value FROM organizations o JOIN event_organizations eo ON eo.organization_id=o.id JOIN events e ON e.id=eo.event_id LEFT JOIN event_registrations er ON er.event_id=e.id AND er.status='REGISTERED' AND er.attendance_status='PRESENT' WHERE {EVENT_SCOPE} GROUP BY o.id,o.name ORDER BY value DESC,o.name LIMIT 10""",
        params,
    )
    top_dz = await _all(
        db,
        f"""SELECT l.name label,count(DISTINCT er.volunteer_user_id) value FROM locations l JOIN event_dzongkhags ed ON ed.dzongkhag_id=l.id JOIN events e ON e.id=ed.event_id LEFT JOIN event_registrations er ON er.event_id=e.id AND er.status='REGISTERED' AND er.attendance_status='PRESENT' WHERE {EVENT_SCOPE} GROUP BY l.id,l.name ORDER BY value DESC,l.name LIMIT 10""",
        params,
    )
    event_statuses = await _all(
        db,
        f"""SELECT initcap(lower(e.status)) label,count(*) value FROM events e WHERE {EVENT_SCOPE} GROUP BY e.status ORDER BY value DESC,e.status""",
        params,
    )
    report_statuses = await _all(
        db,
        f"""SELECT initcap(lower(rep.status)) label,count(*) value FROM event_reports rep JOIN events e ON e.id=rep.event_id WHERE {EVENT_SCOPE} GROUP BY rep.status ORDER BY value DESC,rep.status""",
        params,
    )
    reports_by_org = await _all(
        db,
        f"""SELECT o.name label,count(DISTINCT rep.id) value FROM event_reports rep JOIN events e ON e.id=rep.event_id JOIN event_organizations eo ON eo.event_id=e.id JOIN organizations o ON o.id=eo.organization_id WHERE {EVENT_SCOPE} AND rep.status<>'DRAFT' AND (:date_from IS NULL OR rep.submitted_at::date>=:date_from) AND (:date_to IS NULL OR rep.submitted_at::date<=:date_to) GROUP BY o.id,o.name ORDER BY value DESC,o.name LIMIT 12""",
        params,
    )
    report_status_by_org = await _all(
        db,
        f"""SELECT o.name label,count(DISTINCT rep.id) FILTER (WHERE rep.status='DRAFT') draft,count(DISTINCT rep.id) FILTER (WHERE rep.status='SUBMITTED') submitted,count(DISTINCT rep.id) FILTER (WHERE rep.status='RETURNED') returned,count(DISTINCT rep.id) FILTER (WHERE rep.status='APPROVED') approved FROM event_reports rep JOIN events e ON e.id=rep.event_id JOIN event_organizations eo ON eo.event_id=e.id JOIN organizations o ON o.id=eo.organization_id WHERE {EVENT_SCOPE} GROUP BY o.id,o.name ORDER BY (count(DISTINCT rep.id)) DESC,o.name LIMIT 12""",
        params,
    )
    reports_by_dz = await _all(
        db,
        f"""SELECT l.name label,count(DISTINCT rep.id) value FROM event_reports rep JOIN events e ON e.id=rep.event_id JOIN event_dzongkhags ed ON ed.event_id=e.id JOIN locations l ON l.id=ed.dzongkhag_id WHERE {EVENT_SCOPE} AND rep.status<>'DRAFT' AND (:date_from IS NULL OR rep.submitted_at::date>=:date_from) AND (:date_to IS NULL OR rep.submitted_at::date<=:date_to) GROUP BY l.id,l.name ORDER BY value DESC,l.name LIMIT 20""",
        params,
    )
    submission_trends = await _all(
        db,
        f"""WITH buckets AS (SELECT generate_series(date_trunc('{unit}',coalesce(CAST(:date_from AS timestamp),current_date::timestamp)),date_trunc('{unit}',coalesce(CAST(:date_to AS timestamp),current_date::timestamp)) + CASE WHEN '{unit}'='hour' THEN interval '23 hours' ELSE interval '0' END,interval '{interval}') bucket_start), scoped_events AS (SELECT e.* FROM events e WHERE {EVENT_SCOPE}) SELECT to_char(b.bucket_start,'{label_format}') period,0 registrations,0 participation,(SELECT count(*) FROM event_reports rep JOIN scoped_events e ON e.id=rep.event_id WHERE rep.status<>'DRAFT' AND date_trunc('{unit}',rep.submitted_at)=b.bucket_start) events FROM buckets b ORDER BY b.bucket_start""",
        params,
    )
    participation_frequency = await _all(
        db,
        f"""WITH scoped_events AS (SELECT e.* FROM events e WHERE {EVENT_SCOPE}), frequencies AS (SELECT er.volunteer_user_id,count(DISTINCT er.event_id) total FROM event_registrations er JOIN scoped_events e ON e.id=er.event_id WHERE er.status='REGISTERED' AND er.attendance_status='PRESENT' GROUP BY er.volunteer_user_id) SELECT CASE WHEN total=1 THEN '1 event' WHEN total=2 THEN '2 events' WHEN total=3 THEN '3 events' ELSE '4+ events' END label,count(*) value FROM frequencies GROUP BY CASE WHEN total=1 THEN '1 event' WHEN total=2 THEN '2 events' WHEN total=3 THEN '3 events' ELSE '4+ events' END ORDER BY min(total)""",
        params,
    )
    recent = await _all(
        db,
        f"""SELECT e.id,e.title,e.completed_at,count(DISTINCT er.id) registrations,count(DISTINCT er.id) FILTER (WHERE er.attendance_status='PRESENT') attendance FROM events e LEFT JOIN event_registrations er ON er.event_id=e.id AND er.status='REGISTERED' WHERE e.status='COMPLETED' AND {EVENT_SCOPE} GROUP BY e.id ORDER BY e.completed_at DESC NULLS LAST,e.id DESC LIMIT 8""",
        params,
    )
    org_options = await _all(
        db,
        """SELECT o.id,o.name label FROM organizations o WHERE o.status='ACTIVE' AND (:scope_role='ADMIN' OR (:scope_role='CLUSTER_COORDINATOR' AND EXISTS (SELECT 1 FROM organization_coordinator_assignments a WHERE a.organization_id=o.id AND a.user_id=:scope_user_id AND a.is_active)) OR (:scope_role='DZONGKHAG_COORDINATOR' AND EXISTS (SELECT 1 FROM event_organizations eo JOIN event_dzongkhags ed ON ed.event_id=eo.event_id JOIN administrative_area_coordinator_assignments a ON a.administrative_area_id=ed.dzongkhag_id WHERE eo.organization_id=o.id AND a.user_id=:scope_user_id AND a.is_active))) ORDER BY o.name""",
        params,
    )
    dz_options = await _all(
        db,
        """SELECT l.id,l.name label FROM locations l JOIN location_types lt ON lt.id=l.location_type_id WHERE lt.code='DZONGKHAG' AND l.is_active AND (:scope_role='ADMIN' OR (:scope_role='DZONGKHAG_COORDINATOR' AND EXISTS (SELECT 1 FROM administrative_area_coordinator_assignments a WHERE a.administrative_area_id=l.id AND a.user_id=:scope_user_id AND a.is_active)) OR (:scope_role='CLUSTER_COORDINATOR' AND EXISTS (SELECT 1 FROM events e JOIN event_dzongkhags ed ON ed.event_id=e.id JOIN event_organizations eo ON eo.event_id=e.id JOIN organization_coordinator_assignments a ON a.organization_id=eo.organization_id WHERE ed.dzongkhag_id=l.id AND a.user_id=:scope_user_id AND a.is_active))) ORDER BY l.sort_order,l.name""",
        params,
    )
    event_type_options = await _all(
        db,
        "SELECT id,name label FROM event_types WHERE is_active ORDER BY name",
        params,
    )
    return ReportsOverview(
        filters=filters,
        metrics=metrics,
        trends=[TrendPoint(**r) for r in trends],
        volunteer_distribution=[BreakdownPoint(**r) for r in distributions],
        events_by_category=[BreakdownPoint(**r) for r in categories],
        top_organizations=[BreakdownPoint(**r) for r in top_orgs],
        top_dzongkhags=[BreakdownPoint(**r) for r in top_dz],
        event_statuses=[BreakdownPoint(**r) for r in event_statuses],
        report_statuses=[BreakdownPoint(**r) for r in report_statuses],
        reports_by_organization=[BreakdownPoint(**r) for r in reports_by_org],
        report_status_by_organization=[
            StatusBreakdownPoint(**r) for r in report_status_by_org
        ],
        reports_by_dzongkhag=[BreakdownPoint(**r) for r in reports_by_dz],
        submission_trends=[TrendPoint(**r) for r in submission_trends],
        participation_frequency=[BreakdownPoint(**r) for r in participation_frequency],
        recent_completed_events=[RecentEvent(**r) for r in recent],
        attention=[
            AttentionItem(
                key="pending-events",
                label="Events pending approval",
                count=int(summary["pending_events"]),
                href="/dashboard/events",
            ),
            AttentionItem(
                key="pending-attendance",
                label="Attendance records requiring review",
                count=int(summary["pending_attendance"]),
                href="/dashboard/reports/events",
            ),
            AttentionItem(
                key="pending-reports",
                label="Reports awaiting review",
                count=int(summary["pending_reports"]),
                href="/dashboard/reports/submissions",
            ),
        ],
        options=ReportOptions(
            organizations=[ReportOption(**r) for r in org_options],
            dzongkhags=[ReportOption(**r) for r in dz_options],
            event_types=[ReportOption(**r) for r in event_type_options],
        ),
    )


async def rows(
    db: AsyncSession,
    kind: Literal[
        "volunteers",
        "events",
        "clusters",
        "dzongkhags",
        "submissions",
        "consolidated",
        "mine",
    ],
    pagination: PaginationParams,
    *,
    filters: ReportFilters,
    search: str | None,
    sort_order: Literal["asc", "desc"],
    scope: ReportScope,
) -> tuple[list[ReportRow], PaginationMeta]:
    pattern = search_pattern(search)
    direction = "ASC" if sort_order == "asc" else "DESC"
    queries = {
        "volunteers": (
            f"""FROM users u JOIN user_roles ur ON ur.user_id=u.id JOIN roles role ON role.id=ur.role_id LEFT JOIN user_profiles up ON up.user_id=u.id LEFT JOIN event_registrations er ON er.volunteer_user_id=u.id AND er.status='REGISTERED' AND er.event_id IN (SELECT e.id FROM events e WHERE {EVENT_SCOPE}) WHERE role.code='VOLUNTEER' AND u.deleted_at IS NULL AND (:scope_role='ADMIN' OR er.id IS NOT NULL) AND (coalesce(up.full_name,u.username) ILIKE :pattern ESCAPE '\\' OR u.email ILIKE :pattern ESCAPE '\\')""",
            "u.id,coalesce(up.full_name,u.username) AS \"primary\",u.email secondary,u.status::text status,count(DISTINCT er.event_id)::float events,count(DISTINCT er.event_id) FILTER (WHERE er.attendance_status='PRESENT')::float attendance,max(er.registered_at)::text last_participation",
            "u.id,up.full_name,u.username,u.email,u.status",
            '"primary"',
        ),
        "events": (
            f"""FROM events e JOIN event_types et ON et.id=e.event_type_id LEFT JOIN event_registrations er ON er.event_id=e.id AND er.status='REGISTERED' LEFT JOIN event_reports rep ON rep.event_id=e.id LEFT JOIN event_report_files rf ON rf.report_id=rep.id WHERE {EVENT_SCOPE} AND (e.title ILIKE :pattern ESCAPE '\\' OR et.name ILIKE :pattern ESCAPE '\\')""",
            "e.id,e.title AS \"primary\",et.name secondary,e.status,count(DISTINCT er.id)::float registrations,count(DISTINCT er.id) FILTER (WHERE er.attendance_status='PRESENT')::float participants,coalesce(rep.status,'NOT_STARTED') report_status,left(regexp_replace(coalesce(nullif(rep.activity_key_outcomes,''),rep.results_challenges),'<[^>]+>','','g'),120) outcomes,left(regexp_replace(coalesce(nullif(rep.challenges_risks,''),rep.results_challenges),'<[^>]+>','','g'),120) challenges,count(DISTINCT rf.file_id)::float attachments,e.start_at::text event_date",
            "e.id,e.title,et.name,e.status,e.start_at,rep.status,rep.activity_key_outcomes,rep.results_challenges,rep.challenges_risks",
            "e.start_at",
        ),
        "clusters": (
            f"""FROM event_reports rep JOIN events e ON e.id=rep.event_id JOIN users u ON u.id=rep.submitted_by_user_id LEFT JOIN user_profiles up ON up.user_id=u.id JOIN event_organizations eo ON eo.event_id=e.id JOIN organization_coordinator_assignments a ON a.user_id=u.id AND a.organization_id=eo.organization_id AND a.is_active JOIN organizations o ON o.id=a.organization_id LEFT JOIN event_registrations er ON er.event_id=e.id AND er.status='REGISTERED' WHERE {EVENT_SCOPE} AND rep.status<>'DRAFT' AND (e.title ILIKE :pattern ESCAPE '\\' OR o.name ILIKE :pattern ESCAPE '\\' OR coalesce(up.full_name,u.username) ILIKE :pattern ESCAPE '\\')""",
            "e.id,rep.id report_id,e.title AS \"primary\",string_agg(DISTINCT o.name,', ' ORDER BY o.name) secondary,rep.status,rep.workflow_stage,coalesce(up.full_name,u.username) coordinator,count(DISTINCT er.id) FILTER (WHERE er.attendance_status='PRESENT')::float participation,rep.submitted_at::text submitted_at",
            "e.id,rep.id,e.title,up.full_name,u.username,rep.status,rep.workflow_stage,rep.submitted_at",
            "rep.submitted_at",
        ),
        "submissions": (
            f"""FROM event_reports rep JOIN events e ON e.id=rep.event_id JOIN users u ON u.id=rep.submitted_by_user_id LEFT JOIN user_profiles up ON up.user_id=u.id LEFT JOIN event_registrations er ON er.event_id=e.id AND er.status='REGISTERED' WHERE {EVENT_SCOPE} AND rep.status<>'DRAFT' AND (e.title ILIKE :pattern ESCAPE '\\' OR coalesce(up.full_name,u.username) ILIKE :pattern ESCAPE '\\')""",
            "e.id,rep.id report_id,e.title AS \"primary\",coalesce(up.full_name,u.username) secondary,rep.status,rep.workflow_stage,count(DISTINCT er.id) FILTER (WHERE er.attendance_status='PRESENT')::float participation,rep.submitted_at::text submitted_at",
            "e.id,rep.id,e.title,up.full_name,u.username,rep.status,rep.workflow_stage,rep.submitted_at",
            "rep.submitted_at",
        ),
    }
    queries["dzongkhags"] = (
        f"""FROM event_reports rep JOIN events e ON e.id=rep.event_id JOIN users u ON u.id=rep.submitted_by_user_id LEFT JOIN user_profiles up ON up.user_id=u.id JOIN event_dzongkhags ed ON ed.event_id=e.id JOIN administrative_area_coordinator_assignments a ON a.user_id=u.id AND a.administrative_area_id=ed.dzongkhag_id AND a.is_active JOIN locations l ON l.id=a.administrative_area_id LEFT JOIN event_registrations er ON er.event_id=e.id AND er.status='REGISTERED' WHERE {EVENT_SCOPE} AND rep.status<>'DRAFT' AND (e.title ILIKE :pattern ESCAPE '\\' OR l.name ILIKE :pattern ESCAPE '\\' OR coalesce(up.full_name,u.username) ILIKE :pattern ESCAPE '\\')""",
        "e.id,rep.id report_id,e.title AS \"primary\",string_agg(DISTINCT l.name,', ' ORDER BY l.name) secondary,rep.status,rep.workflow_stage,coalesce(up.full_name,u.username) coordinator,count(DISTINCT er.id) FILTER (WHERE er.attendance_status='PRESENT')::float participation,rep.submitted_at::text submitted_at",
        "e.id,rep.id,e.title,up.full_name,u.username,rep.status,rep.workflow_stage,rep.submitted_at",
        "rep.submitted_at",
    )
    queries["consolidated"] = (
        f"""FROM event_reports rep JOIN events e ON e.id=rep.event_id JOIN users u ON u.id=rep.submitted_by_user_id LEFT JOIN user_profiles up ON up.user_id=u.id WHERE {EVENT_SCOPE} AND rep.status<>'DRAFT' AND (e.title ILIKE :pattern ESCAPE '\\' OR coalesce(up.full_name,u.username) ILIKE :pattern ESCAPE '\\')""",
        "e.id,rep.id report_id,e.title AS \"primary\",coalesce(up.full_name,u.username) secondary,rep.status,rep.workflow_stage,left(regexp_replace(rep.event_summary,'<[^>]+>','','g'),160) activities,left(regexp_replace(coalesce(nullif(rep.activity_key_outcomes,''),rep.results_challenges),'<[^>]+>','','g'),160) achievements,left(regexp_replace(coalesce(nullif(rep.challenges_risks,''),rep.results_challenges),'<[^>]+>','','g'),160) challenges,rep.submitted_at::text submitted_at",
        "e.id,rep.id,e.title,up.full_name,u.username,rep.status,rep.workflow_stage,rep.event_summary,rep.activity_key_outcomes,rep.results_challenges,rep.challenges_risks,rep.submitted_at",
        "rep.submitted_at",
    )
    queries["mine"] = (
        f"""FROM event_reports rep JOIN events e ON e.id=rep.event_id JOIN users u ON u.id=rep.submitted_by_user_id LEFT JOIN user_profiles up ON up.user_id=u.id LEFT JOIN event_registrations er ON er.event_id=e.id AND er.status='REGISTERED' WHERE {EVENT_SCOPE} AND rep.submitted_by_user_id=:scope_user_id AND (e.title ILIKE :pattern ESCAPE '\\' OR coalesce(up.full_name,u.username) ILIKE :pattern ESCAPE '\\')""",
        "e.id,rep.id report_id,e.title AS \"primary\",coalesce(up.full_name,u.username) secondary,rep.status,rep.workflow_stage,count(DISTINCT er.id) FILTER (WHERE er.attendance_status='PRESENT')::float participation,rep.submitted_at::text submitted_at",
        "e.id,rep.id,e.title,up.full_name,u.username,rep.status,rep.workflow_stage,rep.submitted_at",
        "rep.submitted_at",
    )
    from_sql, select_sql, group_sql, order_sql = queries[kind]
    params = {
        **_params(filters, scope),
        "pattern": pattern,
        "limit": pagination.page_size,
        "offset": pagination.offset,
    }
    total = int(
        (
            await db.scalar(
                _statement(
                    f"SELECT count(*) FROM (SELECT 1 {from_sql} GROUP BY {group_sql}) q"
                ),
                params,
            )
        )
        or 0
    )
    data = await _all(
        db,
        f"SELECT {select_sql} {from_sql} GROUP BY {group_sql} ORDER BY {order_sql} {direction},id DESC LIMIT :limit OFFSET :offset",
        params,
    )
    fixed = {"id", "report_id", "primary", "secondary", "status", "workflow_stage"}

    def available_actions(row: dict) -> list[str]:
        if row.get("report_id") is None:
            return []
        if (
            scope.role == "ADMIN"
            and row.get("status") == "SUBMITTED"
            and row.get("workflow_stage") == "ADMIN_REVIEW"
        ):
            return ["APPROVE", "RETURN"]
        if (
            scope.role == "DZONGKHAG_COORDINATOR"
            and row.get("status") == "SUBMITTED"
            and row.get("workflow_stage") == "DZONGKHAG_REVIEW"
        ):
            return ["FORWARD", "RETURN"]
        if scope.role == "CLUSTER_COORDINATOR" and row.get("status") == "RETURNED":
            return ["RESUBMIT"]
        return []

    result = [
        ReportRow(
            id=r["id"],
            report_id=r.get("report_id"),
            primary=r["primary"],
            secondary=r.get("secondary"),
            status=r.get("status"),
            values={k: v for k, v in r.items() if k not in fixed},
            actions=available_actions(r),
        )
        for r in data
    ]
    import math

    pages = math.ceil(total / pagination.page_size)
    return result, PaginationMeta(
        page=pagination.page,
        page_size=pagination.page_size,
        total_items=total,
        total_pages=pages,
        has_next=pagination.page < pages,
        has_previous=pagination.page > 1,
    )
