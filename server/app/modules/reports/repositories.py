import uuid
from dataclasses import dataclass
from typing import Any, Literal

from sqlalchemy import Date, String, Uuid, bindparam, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import BindParameter, TextClause

from app.modules.reports.schemas import (
    AchievementTrendPoint,
    AttentionItem,
    BreakdownPoint,
    EventGenderPoint,
    GenderTrendPoint,
    Metric,
    RecentEvent,
    ReportFilters,
    ReportOption,
    ReportOptions,
    ReportRow,
    ReportsOverview,
    TopVolunteerPoint,
    TrendPoint,
    VolunteerTrendPoint,
)
from app.shared import PaginationMeta, PaginationParams


@dataclass(frozen=True)
class ReportScope:
    user_id: uuid.UUID
    role: Literal["ADMIN", "DZONGKHAG_COORDINATOR", "CLUSTER_COORDINATOR"]
    actor: Any | None = None


def _params(filters: ReportFilters, scope: ReportScope) -> dict:
    return {
        "date_from": filters.date_from,
        "date_to": filters.date_to,
        "organization_id": filters.organization_id,
        "dzongkhag_id": filters.dzongkhag_id,
        "event_type_id": filters.event_type_id,
        "event_status": filters.event_status,
        "gender": filters.gender,
        "volunteer_status": filters.volunteer_status,
        "organization_type_id": filters.organization_type_id,
        "report_status": filters.report_status,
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
    if ":organization_type_id" in sql:
        typed.append(bindparam("organization_type_id", type_=Uuid()))
    if ":scope_user_id" in sql:
        typed.append(bindparam("scope_user_id", type_=Uuid()))
    if ":event_status" in sql:
        typed.append(bindparam("event_status", type_=String()))
    if ":report_status" in sql:
        typed.append(bindparam("report_status", type_=String()))
    if ":gender" in sql:
        typed.append(bindparam("gender", type_=String()))
    if ":volunteer_status" in sql:
        typed.append(bindparam("volunteer_status", type_=String()))
    if ":scope_role" in sql:
        typed.append(bindparam("scope_role", type_=String()))
    return statement.bindparams(*typed)


async def _one(db: AsyncSession, sql: str, params: dict) -> dict:
    return dict((await db.execute(_statement(sql), params)).mappings().one())


async def _all(db: AsyncSession, sql: str, params: dict) -> list[dict]:
    return [dict(row) for row in (await db.execute(_statement(sql), params)).mappings()]


def _page_meta(total: int, pagination: PaginationParams) -> PaginationMeta:
    import math

    pages = math.ceil(total / pagination.page_size)
    return PaginationMeta(
        page=pagination.page,
        page_size=pagination.page_size,
        total_items=total,
        total_pages=pages,
        has_next=pagination.page < pages,
        has_previous=pagination.page > 1,
    )


def _page_rows(data: list[dict], total: int, pagination: PaginationParams):
    return [
        ReportRow(
            id=r["id"],
            primary=r["primary"],
            secondary=r.get("secondary"),
            status=r.get("status"),
            values={
                k: v
                for k, v in r.items()
                if k not in {"id", "primary", "secondary", "status"}
            },
            actions=[],
        )
        for r in data
    ]


EVENT_STATUS = "(CASE WHEN e.status = 'OPEN' AND e.end_at <= now() THEN 'COMPLETED' ELSE e.status END)"
EVENT_START_DATE = "(e.start_at AT TIME ZONE 'Asia/Thimphu')::date"
CERTIFICATE_ISSUED_DATE = "(c.issued_at AT TIME ZONE 'Asia/Thimphu')::date"

# Drafts are private to their creator, so reports never count or list them.
EVENT_SCOPE = f"""
  e.status <> 'DRAFT'
  AND (:date_from IS NULL OR {EVENT_START_DATE} >= :date_from)
  AND (:date_to IS NULL OR {EVENT_START_DATE} <= :date_to)
  AND (:organization_id IS NULL OR EXISTS (
    SELECT 1 FROM event_organizations eo
    WHERE eo.event_id = e.id AND eo.organization_id = :organization_id
  ))
  AND (:dzongkhag_id IS NULL OR EXISTS (
    SELECT 1 FROM event_reporting_dzongkhags ed
    WHERE ed.event_id = e.id AND ed.dzongkhag_id = :dzongkhag_id
  ))
  AND (:event_type_id IS NULL OR e.event_type_id = :event_type_id)
  AND (:event_status IS NULL OR {EVENT_STATUS} = :event_status)
  AND (:organization_type_id IS NULL OR EXISTS (
    SELECT 1 FROM event_organizations filter_eo
    JOIN organizations filter_o ON filter_o.id=filter_eo.organization_id
    WHERE filter_eo.event_id=e.id AND filter_o.organization_type_id=:organization_type_id
  ))
  AND (:gender IS NULL OR EXISTS (
    SELECT 1 FROM event_registrations filter_er
    JOIN user_profiles filter_profile ON filter_profile.user_id=filter_er.volunteer_user_id
    WHERE filter_er.event_id=e.id AND filter_er.status='REGISTERED'
      AND filter_profile.gender::text=:gender
  ))
  AND (:volunteer_status IS NULL OR EXISTS (
    SELECT 1 FROM event_registrations filter_er
    JOIN users filter_user ON filter_user.id=filter_er.volunteer_user_id
    WHERE filter_er.event_id=e.id AND filter_er.status='REGISTERED'
      AND filter_user.status::text=:volunteer_status
  ))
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
          AND scope_oca.started_at <= now()
          AND (scope_oca.ended_at IS NULL OR scope_oca.ended_at > now())
          AND (scope_oca.source_application_id IS NULL OR EXISTS (
            SELECT 1 FROM coordinator_applications app
            WHERE app.id=scope_oca.source_application_id
              AND app.applicant_user_id=scope_oca.user_id
              AND app.status='APPROVED' AND app.psea_status='APPROVED'
          ))
      )
    )
    OR (
      :scope_role = 'DZONGKHAG_COORDINATOR'
      AND EXISTS (
        SELECT 1 FROM event_reporting_dzongkhags scope_ed
        JOIN administrative_area_coordinator_assignments scope_aca
          ON scope_aca.administrative_area_id = scope_ed.dzongkhag_id
        WHERE scope_ed.event_id = e.id
          AND scope_aca.user_id = :scope_user_id
          AND scope_aca.is_active
          AND scope_aca.started_at <= now()
          AND (scope_aca.ended_at IS NULL OR scope_aca.ended_at > now())
          AND (scope_aca.source_application_id IS NULL OR EXISTS (
            SELECT 1 FROM coordinator_applications app
            WHERE app.id=scope_aca.source_application_id
              AND app.applicant_user_id=scope_aca.user_id
              AND app.status='APPROVED' AND app.psea_status='APPROVED'
          ))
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


async def activity_summary(
    db: AsyncSession, filters: ReportFilters, scope: ReportScope
) -> dict:
    params = _params(filters, scope)
    return await _one(
        db,
        f"""
        WITH scoped_events AS (SELECT e.*, {EVENT_STATUS} AS effective_status FROM events e WHERE {EVENT_SCOPE}),
        registrations AS (
          SELECT er.* FROM event_registrations er
          JOIN scoped_events e ON e.id=er.event_id WHERE er.status='REGISTERED' AND (:gender IS NULL OR EXISTS (SELECT 1 FROM user_profiles report_filter_profile WHERE report_filter_profile.user_id=er.volunteer_user_id AND report_filter_profile.gender::text=:gender)) AND (:volunteer_status IS NULL OR EXISTS (SELECT 1 FROM users report_filter_user WHERE report_filter_user.id=er.volunteer_user_id AND report_filter_user.status::text=:volunteer_status))
        )
        SELECT
          (SELECT count(*) FROM scoped_events WHERE effective_status='COMPLETED') completed_events,
          (SELECT count(*) FROM scoped_events WHERE approval_status='PENDING') pending_events,
          (SELECT count(*) FROM scoped_events) total_events,
          (SELECT count(*) FROM event_reports rep JOIN scoped_events e ON e.id=rep.event_id
            WHERE rep.status='SUBMITTED' AND (
              (:scope_role='ADMIN' AND rep.workflow_stage='ADMIN_REVIEW')
              OR (:scope_role='DZONGKHAG_COORDINATOR' AND rep.workflow_stage='DZONGKHAG_REVIEW')
              OR (:scope_role='CLUSTER_COORDINATOR')
            )) pending_reports,
          (SELECT count(*) FROM registrations) registrations,
          (SELECT count(*) FROM registrations WHERE attendance_status='PRESENT' AND (NOT attendance_review_required OR attendance_review_resolved)) attendance,
          (SELECT count(DISTINCT volunteer_user_id) FROM registrations
            WHERE attendance_status='PRESENT' AND (NOT attendance_review_required OR attendance_review_resolved)) unique_participants,
          (SELECT count(*) FROM registrations WHERE attendance_review_required AND NOT attendance_review_resolved) pending_attendance,
          (SELECT count(*) FROM scoped_events e
            WHERE e.effective_status='COMPLETED' AND NOT EXISTS (
              SELECT 1 FROM event_reports rep
              WHERE rep.event_id=e.id AND rep.status IN ('SUBMITTED','APPROVED')
            )) reports_due,
          (SELECT count(DISTINCT eo.organization_id) FROM event_organizations eo
            JOIN scoped_events e ON e.id=eo.event_id) participating_organizations,
          (SELECT coalesce(sum(sh.hours),0)::float FROM service_hour_records sh
            JOIN events e ON e.id=sh.event_id
            WHERE sh.status='VERIFIED' AND {EVENT_SCOPE}
              AND (:gender IS NULL OR EXISTS (
                SELECT 1 FROM user_profiles hp WHERE hp.user_id=sh.volunteer_user_id
                  AND hp.gender::text=:gender
              ))
              AND (:volunteer_status IS NULL OR EXISTS (
                SELECT 1 FROM users hu WHERE hu.id=sh.volunteer_user_id
                  AND hu.status::text=:volunteer_status
              ))) volunteer_service_hours
        """,
        params,
    )


async def activity_report_evidence(
    db: AsyncSession, filters: ReportFilters, scope: ReportScope
) -> list[dict]:
    return await _all(
        db,
        f"""
        SELECT e.id, {EVENT_START_DATE} AS day, count(*) OVER () AS total,
          coalesce(rep.status, 'NOT_STARTED') AS status, rep.workflow_stage,
          EXISTS (SELECT 1 FROM event_report_files f WHERE f.report_id=rep.id) AS has_annex,
          nullif(trim(regexp_replace(rep.event_summary, '<[^>]+>', '', 'g')), '') IS NOT NULL AS has_summary,
          nullif(trim(regexp_replace(rep.activity_key_outcomes, '<[^>]+>', '', 'g')), '') IS NOT NULL AS has_outcomes,
          CASE WHEN rep.status='APPROVED' THEN left(rep.activity_key_outcomes, 1800) END AS outcomes,
          CASE WHEN rep.status='APPROVED' THEN left(rep.challenges_risks, 1800) END AS challenges,
          CASE WHEN rep.status='APPROVED' THEN left(rep.upcoming_plans, 1800) END AS upcoming_plans
        FROM events e LEFT JOIN event_reports rep ON rep.event_id=e.id AND (
          :scope_role='ADMIN' OR rep.status<>'DRAFT' OR rep.submitted_by_user_id=:scope_user_id
        )
        WHERE {EVENT_SCOPE} AND {EVENT_STATUS}='COMPLETED'
        ORDER BY e.start_at DESC, e.id
        LIMIT 12
        """,
        _params(filters, scope),
    )


async def activity_baseline(
    db: AsyncSession, filters: ReportFilters, scope: ReportScope, days: int
):
    return await _all(
        db,
        f"""
        SELECT (CAST(:date_to AS date) - {EVENT_START_DATE}) / :days AS window_index,
          count(DISTINCT e.id) AS events,
          count(DISTINCT er.volunteer_user_id) FILTER (
            WHERE er.attendance_status='PRESENT'
              AND (NOT er.attendance_review_required OR er.attendance_review_resolved)
          ) AS unique_participants
        FROM events e LEFT JOIN event_registrations er ON er.event_id=e.id AND er.status='REGISTERED' AND (:gender IS NULL OR EXISTS (SELECT 1 FROM user_profiles report_filter_profile WHERE report_filter_profile.user_id=er.volunteer_user_id AND report_filter_profile.gender::text=:gender)) AND (:volunteer_status IS NULL OR EXISTS (SELECT 1 FROM users report_filter_user WHERE report_filter_user.id=er.volunteer_user_id AND report_filter_user.status::text=:volunteer_status))
        WHERE {EVENT_SCOPE} AND {EVENT_STATUS}='COMPLETED'
        GROUP BY window_index ORDER BY window_index
        """,
        {**_params(filters, scope), "days": days},
    )


async def visible_activity_ids(
    db: AsyncSession, scope: ReportScope, event_ids: set[uuid.UUID]
) -> set[str]:
    if not event_ids:
        return set()
    statement = _statement(
        f"SELECT e.id FROM events e WHERE {EVENT_SCOPE} AND e.id IN :event_ids"
    ).bindparams(bindparam("event_ids", expanding=True, type_=Uuid()))
    rows = await db.scalars(
        statement, {**_params(ReportFilters(), scope), "event_ids": sorted(event_ids)}
    )
    return {str(event_id) for event_id in rows}


async def overview(
    db: AsyncSession, filters: ReportFilters, scope: ReportScope
) -> ReportsOverview:
    params = _params(filters, scope)
    summary = await activity_summary(db, filters, scope)
    registrations = int(summary["registrations"])
    attendance = int(summary["attendance"])
    rate = attendance_rate(attendance, registrations)
    metric_defs = [
        ("total_events", "Total events", "count", "/dashboard/reports/events"),
        ("completed_events", "Completed events", "count", "/dashboard/reports/events"),
        ("registrations", "Event registrations", "count", "/dashboard/reports/events"),
        ("attendance", "Actual participation", "count", "/dashboard/reports/events"),
        (
            "unique_participants",
            "Unique participating volunteers",
            "count",
            "/dashboard/reports/volunteers",
        ),
        ("attendance_rate", "Attendance rate", "percent", "/dashboard/reports/events"),
        (
            "volunteer_service_hours",
            "Verified volunteer service hours",
            "hours",
            "/dashboard/reports/events",
        ),
        (
            "reports_due",
            "Event reports requiring submission",
            "count",
            "/dashboard/reports/events",
        ),
        (
            "participating_organizations",
            "Participating schools/clusters",
            "count",
            "/dashboard/reports/events",
        ),
    ]
    values = {**summary, "attendance_rate": rate}
    metrics = [
        Metric(key=k, label=l, value=float(values[k]), unit=u, detail_href=h)
        for k, l, u, h in metric_defs
    ]

    # Volunteer population is scoped independently from event participation so
    # the overview distinguishes enrolled volunteers from event attendees.
    volunteer_population = await _one(
        db,
        """WITH scoped_volunteers AS (
          SELECT DISTINCT u.id,
            u.volunteer_enrolled_at,
            CASE WHEN p.gender='MALE' THEN 'Male'
              WHEN p.gender='FEMALE' THEN 'Female'
              WHEN p.gender='OTHER' THEN 'Other'
              WHEN p.gender='PREFER_NOT_TO_SAY' THEN 'Prefer not to say'
              ELSE 'Not reported' END gender
          FROM users u LEFT JOIN user_profiles p ON p.user_id=u.id
          WHERE u.deleted_at IS NULL AND u.volunteer_enrolled_at IS NOT NULL
            AND (:gender IS NULL OR p.gender::text=:gender)
            AND (:volunteer_status IS NULL OR u.status::text=:volunteer_status)
            AND (:organization_type_id IS NULL OR EXISTS (
              SELECT 1 FROM organization_memberships m JOIN organizations o
                ON o.id=m.organization_id
              WHERE m.user_id=u.id AND m.status='ACTIVE'
                AND o.organization_type_id=:organization_type_id
            ))
            AND (:organization_id IS NULL OR :organization_type_id IS NULL OR EXISTS (
              SELECT 1 FROM organizations selected_org
              WHERE selected_org.id=:organization_id
                AND selected_org.organization_type_id=:organization_type_id
            ))
            AND (:organization_id IS NULL OR EXISTS (
              SELECT 1 FROM organization_memberships m
              WHERE m.user_id=u.id AND m.organization_id=:organization_id
                AND m.status='ACTIVE'
            ))
            AND (:dzongkhag_id IS NULL OR EXISTS (
              WITH RECURSIVE descendants AS (
                SELECT id FROM locations WHERE id=:dzongkhag_id
                UNION ALL SELECT child.id FROM locations child
                  JOIN descendants parent ON child.parent_id=parent.id
              )
              SELECT 1 FROM organization_memberships m JOIN organizations o
                ON o.id=m.organization_id
              WHERE m.user_id=u.id AND m.status='ACTIVE' AND o.status='ACTIVE'
                AND o.address_location_id IN (SELECT id FROM descendants)
            ))
            AND (:scope_role='ADMIN' OR EXISTS (
              SELECT 1 FROM organization_memberships m
              JOIN organizations o ON o.id=m.organization_id
              WHERE m.user_id=u.id AND m.status='ACTIVE' AND o.status='ACTIVE'
                AND (
                  (:scope_role='CLUSTER_COORDINATOR' AND EXISTS (
                    SELECT 1 FROM organization_coordinator_assignments a
                    WHERE a.organization_id=o.id AND a.user_id=:scope_user_id
                      AND a.is_active AND a.started_at<=now()
                      AND (a.ended_at IS NULL OR a.ended_at>now())
                  )) OR (:scope_role='DZONGKHAG_COORDINATOR' AND EXISTS (
                    WITH RECURSIVE assigned_areas AS (
                      SELECT administrative_area_id id
                      FROM administrative_area_coordinator_assignments
                      WHERE user_id=:scope_user_id AND is_active
                        AND started_at<=now()
                        AND (ended_at IS NULL OR ended_at>now())
                      UNION ALL SELECT child.id FROM locations child
                        JOIN assigned_areas parent ON child.parent_id=parent.id
                    )
                    SELECT 1 FROM locations area
                    WHERE area.id=o.address_location_id
                      AND area.id IN (SELECT id FROM assigned_areas)
                  ))
                )
            ))
        ) SELECT count(*) total_volunteers FROM scoped_volunteers""",
        params,
    )
    metrics.append(
        Metric(
            key="total_volunteers",
            label="Total volunteers",
            value=float(volunteer_population["total_volunteers"]),
            unit="count",
        )
    )

    bucket = {
        "daily": ("hour", "1 hour", "HH24:00"),
        "weekly": ("day", "1 day", "Dy DD"),
        "monthly": ("week", "1 week", "DD Mon"),
        "yearly": ("month", "1 month", "Mon"),
    }[filters.period]
    unit, interval, label_format = bucket
    volunteer_growth = await _all(
        db,
        f"""WITH buckets AS (SELECT generate_series(
          date_trunc('{unit}', coalesce(CAST(:date_from AS timestamp), current_date::timestamp)),
          date_trunc('{unit}', coalesce(CAST(:date_to AS timestamp), current_date::timestamp)),
          interval '{interval}') bucket_start),
        scoped AS (
          SELECT DISTINCT u.id,u.volunteer_enrolled_at FROM users u
          JOIN organization_memberships m ON m.user_id=u.id AND m.status='ACTIVE'
          JOIN organizations o ON o.id=m.organization_id AND o.status='ACTIVE'
          WHERE u.deleted_at IS NULL AND u.volunteer_enrolled_at IS NOT NULL
            AND (:gender IS NULL OR EXISTS (SELECT 1 FROM user_profiles p WHERE p.user_id=u.id AND p.gender::text=:gender))
            AND (:volunteer_status IS NULL OR u.status::text=:volunteer_status)
            AND (:organization_type_id IS NULL OR o.organization_type_id=:organization_type_id)
            AND (:organization_id IS NULL OR o.id=:organization_id)
            AND (:dzongkhag_id IS NULL OR EXISTS (WITH RECURSIVE areas AS (
              SELECT id FROM locations WHERE id=:dzongkhag_id UNION ALL
              SELECT child.id FROM locations child JOIN areas parent ON child.parent_id=parent.id
            ) SELECT 1 FROM areas WHERE id=o.address_location_id))
            AND (:scope_role='ADMIN' OR (:scope_role='CLUSTER_COORDINATOR' AND EXISTS (
              SELECT 1 FROM organization_coordinator_assignments a WHERE a.organization_id=o.id
                AND a.user_id=:scope_user_id AND a.is_active AND a.started_at<=now()
                AND (a.ended_at IS NULL OR a.ended_at>now())
            )) OR (:scope_role='DZONGKHAG_COORDINATOR' AND EXISTS (
              WITH RECURSIVE areas AS (
                SELECT administrative_area_id id FROM administrative_area_coordinator_assignments
                WHERE user_id=:scope_user_id AND is_active AND started_at<=now()
                  AND (ended_at IS NULL OR ended_at>now())
                UNION ALL SELECT child.id FROM locations child JOIN areas parent ON child.parent_id=parent.id
              ) SELECT 1 FROM areas WHERE id=o.address_location_id
            )))
        ) SELECT to_char(b.bucket_start,'{label_format}') period,
          (SELECT count(*) FROM scoped v
            WHERE date_trunc('{unit}', v.volunteer_enrolled_at AT TIME ZONE 'Asia/Thimphu') = b.bucket_start) volunteers
        FROM buckets b ORDER BY b.bucket_start""",
        params,
    )
    top_volunteers = await _all(
        db,
        f"""SELECT coalesce(nullif(trim(concat_ws(' ',p.first_name,p.last_name)),''),u.email) name,
          count(DISTINCT e.id) events
        FROM event_registrations er JOIN events e ON e.id=er.event_id
        JOIN users u ON u.id=er.volunteer_user_id AND u.deleted_at IS NULL
        LEFT JOIN user_profiles p ON p.user_id=u.id
        WHERE er.status='REGISTERED' AND er.attendance_status='PRESENT'
          AND (NOT er.attendance_review_required OR er.attendance_review_resolved)
          AND {EVENT_SCOPE}
          AND (:gender IS NULL OR p.gender::text=:gender)
          AND (:volunteer_status IS NULL OR u.status::text=:volunteer_status)
          AND EXISTS (
            SELECT 1 FROM organization_memberships member
            JOIN organizations organization ON organization.id=member.organization_id
            WHERE member.user_id=u.id AND member.status='ACTIVE'
              AND organization.status='ACTIVE'
              AND (:organization_id IS NULL OR organization.id=:organization_id)
              AND (:organization_type_id IS NULL OR organization.organization_type_id=:organization_type_id)
              AND (:scope_role='ADMIN' OR
                (:scope_role='CLUSTER_COORDINATOR' AND EXISTS (
                  SELECT 1 FROM organization_coordinator_assignments assignment
                  WHERE assignment.organization_id=organization.id
                    AND assignment.user_id=:scope_user_id AND assignment.is_active
                    AND assignment.started_at<=now()
                    AND (assignment.ended_at IS NULL OR assignment.ended_at>now())
                )) OR (:scope_role='DZONGKHAG_COORDINATOR' AND organization.address_location_id IN (
                  WITH RECURSIVE assigned_areas AS (
                    SELECT administrative_area_id id
                    FROM administrative_area_coordinator_assignments
                    WHERE user_id=:scope_user_id AND is_active AND started_at<=now()
                      AND (ended_at IS NULL OR ended_at>now())
                    UNION ALL SELECT child.id FROM locations child
                      JOIN assigned_areas parent ON child.parent_id=parent.id
                  ) SELECT id FROM assigned_areas
                )))
          )
        GROUP BY u.id,p.first_name,p.last_name,u.email
        ORDER BY events DESC,name LIMIT 8""",
        params,
    )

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
            WHERE er.status='REGISTERED' AND (:gender IS NULL OR EXISTS (SELECT 1 FROM user_profiles report_filter_profile WHERE report_filter_profile.user_id=er.volunteer_user_id AND report_filter_profile.gender::text=:gender)) AND (:volunteer_status IS NULL OR EXISTS (SELECT 1 FROM users report_filter_user WHERE report_filter_user.id=er.volunteer_user_id AND report_filter_user.status::text=:volunteer_status)) AND date_trunc('{unit}',e.start_at)=b.bucket_start) registrations,
          (SELECT count(DISTINCT er.volunteer_user_id) FROM event_registrations er JOIN scoped_events e ON e.id=er.event_id
            WHERE er.status='REGISTERED' AND (:gender IS NULL OR EXISTS (SELECT 1 FROM user_profiles report_filter_profile WHERE report_filter_profile.user_id=er.volunteer_user_id AND report_filter_profile.gender::text=:gender)) AND (:volunteer_status IS NULL OR EXISTS (SELECT 1 FROM users report_filter_user WHERE report_filter_user.id=er.volunteer_user_id AND report_filter_user.status::text=:volunteer_status)) AND er.attendance_status='PRESENT' AND (NOT attendance_review_required OR attendance_review_resolved) AND date_trunc('{unit}',e.start_at)=b.bucket_start) participation,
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
    top_orgs = await _all(
        db,
        f"""SELECT o.name label,count(DISTINCT er.volunteer_user_id) value FROM organizations o JOIN event_organizations eo ON eo.organization_id=o.id JOIN events e ON e.id=eo.event_id LEFT JOIN event_registrations er ON er.event_id=e.id AND er.status='REGISTERED' AND (:gender IS NULL OR EXISTS (SELECT 1 FROM user_profiles report_filter_profile WHERE report_filter_profile.user_id=er.volunteer_user_id AND report_filter_profile.gender::text=:gender)) AND (:volunteer_status IS NULL OR EXISTS (SELECT 1 FROM users report_filter_user WHERE report_filter_user.id=er.volunteer_user_id AND report_filter_user.status::text=:volunteer_status)) AND er.attendance_status='PRESENT' AND (NOT attendance_review_required OR attendance_review_resolved) WHERE {EVENT_SCOPE} GROUP BY o.id,o.name ORDER BY value DESC,o.name LIMIT 10""",
        params,
    )
    school_attendance_rates = await _all(
        db,
        f"""SELECT o.name label,
          CASE WHEN count(DISTINCT er.id)=0 THEN 0 ELSE round(
            count(DISTINCT er.id) FILTER (
              WHERE er.attendance_status='PRESENT'
                AND (NOT er.attendance_review_required OR er.attendance_review_resolved)
            ) * 100.0 / count(DISTINCT er.id), 1
          ) END value
          FROM organizations o
          JOIN event_organizations eo ON eo.organization_id=o.id
          JOIN events e ON e.id=eo.event_id
          LEFT JOIN event_registrations er
            ON er.event_id=e.id AND er.status='REGISTERED' AND (:gender IS NULL OR EXISTS (SELECT 1 FROM user_profiles report_filter_profile WHERE report_filter_profile.user_id=er.volunteer_user_id AND report_filter_profile.gender::text=:gender)) AND (:volunteer_status IS NULL OR EXISTS (SELECT 1 FROM users report_filter_user WHERE report_filter_user.id=er.volunteer_user_id AND report_filter_user.status::text=:volunteer_status))
          WHERE {EVENT_SCOPE}
          GROUP BY o.id,o.name
          HAVING count(DISTINCT er.id)>0
          ORDER BY value DESC,o.name LIMIT 20""",
        params,
    )
    top_dz = await _all(
        db,
        f"""SELECT l.name label,count(DISTINCT er.volunteer_user_id) value FROM locations l JOIN event_reporting_dzongkhags ed ON ed.dzongkhag_id=l.id JOIN events e ON e.id=ed.event_id LEFT JOIN event_registrations er ON er.event_id=e.id AND er.status='REGISTERED' AND (:gender IS NULL OR EXISTS (SELECT 1 FROM user_profiles report_filter_profile WHERE report_filter_profile.user_id=er.volunteer_user_id AND report_filter_profile.gender::text=:gender)) AND (:volunteer_status IS NULL OR EXISTS (SELECT 1 FROM users report_filter_user WHERE report_filter_user.id=er.volunteer_user_id AND report_filter_user.status::text=:volunteer_status)) AND er.attendance_status='PRESENT' AND (NOT attendance_review_required OR attendance_review_resolved) WHERE {EVENT_SCOPE} GROUP BY l.id,l.name ORDER BY value DESC,l.name LIMIT 20""",
        params,
    )
    reports_by_org = await _all(
        db,
        f"""SELECT o.name label,count(DISTINCT rep.id) value FROM event_reports rep JOIN events e ON e.id=rep.event_id JOIN event_organizations eo ON eo.event_id=e.id JOIN organizations o ON o.id=eo.organization_id WHERE {EVENT_SCOPE} AND rep.status<>'DRAFT' AND (:date_from IS NULL OR rep.submitted_at::date>=:date_from) AND (:date_to IS NULL OR rep.submitted_at::date<=:date_to) GROUP BY o.id,o.name ORDER BY value DESC,o.name LIMIT 12""",
        params,
    )
    reports_by_dz = await _all(
        db,
        f"""SELECT l.name label,count(DISTINCT rep.id) value FROM event_reports rep JOIN events e ON e.id=rep.event_id JOIN event_reporting_dzongkhags ed ON ed.event_id=e.id JOIN locations l ON l.id=ed.dzongkhag_id WHERE {EVENT_SCOPE} AND rep.status<>'DRAFT' AND (:date_from IS NULL OR rep.submitted_at::date>=:date_from) AND (:date_to IS NULL OR rep.submitted_at::date<=:date_to) GROUP BY l.id,l.name ORDER BY value DESC,l.name LIMIT 20""",
        params,
    )
    submission_trends = await _all(
        db,
        f"""WITH buckets AS (SELECT generate_series(date_trunc('{unit}',coalesce(CAST(:date_from AS timestamp),current_date::timestamp)),date_trunc('{unit}',coalesce(CAST(:date_to AS timestamp),current_date::timestamp)) + CASE WHEN '{unit}'='hour' THEN interval '23 hours' ELSE interval '0' END,interval '{interval}') bucket_start), scoped_events AS (SELECT e.* FROM events e WHERE {EVENT_SCOPE}) SELECT to_char(b.bucket_start,'{label_format}') period,0 registrations,0 participation,(SELECT count(*) FROM event_reports rep JOIN scoped_events e ON e.id=rep.event_id WHERE rep.status<>'DRAFT' AND date_trunc('{unit}',rep.submitted_at)=b.bucket_start) events FROM buckets b ORDER BY b.bucket_start""",
        params,
    )
    participation_frequency = await _all(
        db,
        f"""WITH scoped_events AS (SELECT e.* FROM events e WHERE {EVENT_SCOPE}), frequencies AS (SELECT er.volunteer_user_id,count(DISTINCT er.event_id) total FROM event_registrations er JOIN scoped_events e ON e.id=er.event_id WHERE er.status='REGISTERED' AND (:gender IS NULL OR EXISTS (SELECT 1 FROM user_profiles report_filter_profile WHERE report_filter_profile.user_id=er.volunteer_user_id AND report_filter_profile.gender::text=:gender)) AND (:volunteer_status IS NULL OR EXISTS (SELECT 1 FROM users report_filter_user WHERE report_filter_user.id=er.volunteer_user_id AND report_filter_user.status::text=:volunteer_status)) AND er.attendance_status='PRESENT' AND (NOT attendance_review_required OR attendance_review_resolved) GROUP BY er.volunteer_user_id) SELECT CASE WHEN total=1 THEN '1 event' WHEN total=2 THEN '2 events' WHEN total=3 THEN '3 events' ELSE '4+ events' END label,count(*) value FROM frequencies GROUP BY CASE WHEN total=1 THEN '1 event' WHEN total=2 THEN '2 events' WHEN total=3 THEN '3 events' ELSE '4+ events' END ORDER BY min(total)""",
        params,
    )
    participation_by_gender = await _all(
        db,
        f"""WITH scoped_events AS (SELECT e.* FROM events e WHERE {EVENT_SCOPE}),
        participants AS (
          SELECT DISTINCT er.volunteer_user_id,
            CASE
              WHEN p.gender='MALE' THEN 'Male'
              WHEN p.gender='FEMALE' THEN 'Female'
              WHEN p.gender='OTHER' THEN 'Other'
              WHEN p.gender='PREFER_NOT_TO_SAY' THEN 'Prefer not to say'
              ELSE 'Not reported'
            END label
          FROM event_registrations er
          JOIN scoped_events e ON e.id=er.event_id
          JOIN users u ON u.id=er.volunteer_user_id AND u.deleted_at IS NULL
          LEFT JOIN user_profiles p ON p.user_id=u.id
          WHERE er.status='REGISTERED' AND (:gender IS NULL OR EXISTS (SELECT 1 FROM user_profiles report_filter_profile WHERE report_filter_profile.user_id=er.volunteer_user_id AND report_filter_profile.gender::text=:gender)) AND (:volunteer_status IS NULL OR EXISTS (SELECT 1 FROM users report_filter_user WHERE report_filter_user.id=er.volunteer_user_id AND report_filter_user.status::text=:volunteer_status)) AND er.attendance_status='PRESENT'
            AND (NOT er.attendance_review_required OR er.attendance_review_resolved)
        )
        SELECT label,count(*) value FROM participants
        GROUP BY label
        ORDER BY CASE label WHEN 'Female' THEN 1 WHEN 'Male' THEN 2
          WHEN 'Other' THEN 3 WHEN 'Prefer not to say' THEN 4 ELSE 5 END""",
        params,
    )
    gender_participation_trends = await _all(
        db,
        f"""WITH buckets AS (SELECT generate_series(
          date_trunc('{unit}', coalesce(CAST(:date_from AS timestamp), current_date::timestamp)),
          date_trunc('{unit}', coalesce(CAST(:date_to AS timestamp), current_date::timestamp))
            + CASE WHEN '{unit}'='hour' THEN interval '23 hours' ELSE interval '0' END,
          interval '{interval}') bucket_start),
        scoped_events AS (SELECT e.* FROM events e WHERE {EVENT_SCOPE})
        SELECT to_char(b.bucket_start,'{label_format}') period,
          count(DISTINCT er.volunteer_user_id) FILTER (WHERE profile.gender='MALE') male,
          count(DISTINCT er.volunteer_user_id) FILTER (WHERE profile.gender='FEMALE') female
        FROM buckets b
        LEFT JOIN scoped_events e ON date_trunc('{unit}',e.start_at)=b.bucket_start
        LEFT JOIN event_registrations er ON er.event_id=e.id
          AND er.status='REGISTERED' AND (:gender IS NULL OR EXISTS (SELECT 1 FROM user_profiles report_filter_profile WHERE report_filter_profile.user_id=er.volunteer_user_id AND report_filter_profile.gender::text=:gender)) AND (:volunteer_status IS NULL OR EXISTS (SELECT 1 FROM users report_filter_user WHERE report_filter_user.id=er.volunteer_user_id AND report_filter_user.status::text=:volunteer_status)) AND er.attendance_status='PRESENT'
          AND (NOT er.attendance_review_required OR er.attendance_review_resolved)
        LEFT JOIN users participant ON participant.id=er.volunteer_user_id
          AND participant.deleted_at IS NULL
        LEFT JOIN user_profiles profile ON profile.user_id=participant.id
        GROUP BY b.bucket_start ORDER BY b.bucket_start""",
        params,
    )
    event_participation_by_gender = await _all(
        db,
        f"""SELECT e.title label,
          count(DISTINCT er.volunteer_user_id) FILTER (WHERE p.gender='MALE') male,
          count(DISTINCT er.volunteer_user_id) FILTER (WHERE p.gender='FEMALE') female
          FROM events e
          LEFT JOIN event_registrations er ON er.event_id=e.id
            AND er.status='REGISTERED' AND er.attendance_status='PRESENT'
            AND (NOT er.attendance_review_required OR er.attendance_review_resolved)
            AND (:gender IS NULL OR EXISTS (SELECT 1 FROM user_profiles gp WHERE gp.user_id=er.volunteer_user_id AND gp.gender::text=:gender))
            AND (:volunteer_status IS NULL OR EXISTS (SELECT 1 FROM users gu WHERE gu.id=er.volunteer_user_id AND gu.status::text=:volunteer_status))
          LEFT JOIN user_profiles p ON p.user_id=er.volunteer_user_id
          WHERE {EVENT_SCOPE}
          GROUP BY e.id,e.title,e.start_at
          ORDER BY e.start_at DESC,e.id DESC LIMIT 12""",
        params,
    )
    volunteers_by_gender = await _all(
        db,
        """WITH volunteer_population AS (
          SELECT DISTINCT u.id,
            CASE
              WHEN p.gender='MALE' THEN 'Male'
              WHEN p.gender='FEMALE' THEN 'Female'
              WHEN p.gender='OTHER' THEN 'Other'
              WHEN p.gender='PREFER_NOT_TO_SAY' THEN 'Prefer not to say'
              ELSE 'Not reported'
            END label
          FROM users u
          LEFT JOIN user_profiles p ON p.user_id=u.id
          WHERE u.deleted_at IS NULL
            AND u.volunteer_enrolled_at IS NOT NULL
            AND (:gender IS NULL OR p.gender::text=:gender)
            AND (:volunteer_status IS NULL OR u.status::text=:volunteer_status)
            AND (:organization_type_id IS NULL OR EXISTS (
              SELECT 1 FROM organization_memberships type_membership
              JOIN organizations type_org ON type_org.id=type_membership.organization_id
              WHERE type_membership.user_id=u.id AND type_membership.status='ACTIVE'
                AND type_org.organization_type_id=:organization_type_id
            ))
            AND (:organization_id IS NULL OR :organization_type_id IS NULL OR EXISTS (
              SELECT 1 FROM organizations selected_org
              WHERE selected_org.id=:organization_id
                AND selected_org.organization_type_id=:organization_type_id
            ))
            AND (
              :organization_id IS NULL OR EXISTS (
                SELECT 1 FROM organization_memberships m
                WHERE m.user_id=u.id AND m.organization_id=:organization_id
                  AND m.status='ACTIVE'
              )
            )
            AND (
              :dzongkhag_id IS NULL OR EXISTS (
                WITH RECURSIVE descendants AS (
                  SELECT id FROM locations WHERE id=:dzongkhag_id
                  UNION ALL
                  SELECT child.id FROM locations child
                  JOIN descendants parent ON child.parent_id=parent.id
                )
                SELECT 1 FROM organization_memberships m
                JOIN organizations o ON o.id=m.organization_id
                WHERE m.user_id=u.id AND m.status='ACTIVE'
                  AND o.status='ACTIVE'
                  AND o.address_location_id IN (SELECT id FROM descendants)
              )
            )
            AND (
              :scope_role = 'ADMIN'
              OR (
                :scope_role = 'CLUSTER_COORDINATOR'
                AND EXISTS (
                  SELECT 1 FROM organization_coordinator_assignments assignment
                  JOIN organization_memberships membership
                    ON membership.organization_id=assignment.organization_id
                   AND membership.user_id=u.id AND membership.status='ACTIVE'
                  WHERE assignment.user_id=:scope_user_id
                    AND assignment.is_active
                    AND assignment.started_at <= now()
                    AND (assignment.ended_at IS NULL OR assignment.ended_at > now())
                )
              )
              OR (
                :scope_role = 'DZONGKHAG_COORDINATOR'
                AND EXISTS (
                  WITH RECURSIVE assigned_areas AS (
                    SELECT administrative_area_id id
                    FROM administrative_area_coordinator_assignments
                    WHERE user_id=:scope_user_id AND is_active
                      AND started_at <= now()
                      AND (ended_at IS NULL OR ended_at > now())
                    UNION ALL
                    SELECT child.id FROM locations child
                    JOIN assigned_areas parent ON child.parent_id=parent.id
                  ), volunteer_organizations AS (
                    SELECT organization_id
                    FROM organization_memberships
                    WHERE user_id=u.id AND status='ACTIVE'
                  )
                  SELECT 1 FROM organization_memberships membership
                  JOIN organizations o ON o.id=membership.organization_id
                  WHERE membership.user_id=u.id AND membership.status='ACTIVE'
                    AND o.status='ACTIVE'
                    AND o.address_location_id IN (SELECT id FROM assigned_areas)
                    AND o.id IN (SELECT organization_id FROM volunteer_organizations)
                )
              )
            )
        )
        SELECT label,count(*) value FROM volunteer_population
        GROUP BY label
        ORDER BY CASE label WHEN 'Female' THEN 1 WHEN 'Male' THEN 2
          WHEN 'Other' THEN 3 WHEN 'Prefer not to say' THEN 4 ELSE 5 END""",
        params,
    )
    recent = await _all(
        db,
        f"""SELECT e.id,e.title,coalesce(e.completed_at,e.end_at) completed_at,count(DISTINCT er.id) registrations,count(DISTINCT er.id) FILTER (WHERE er.attendance_status='PRESENT' AND (NOT attendance_review_required OR attendance_review_resolved)) attendance FROM events e LEFT JOIN event_registrations er ON er.event_id=e.id AND er.status='REGISTERED' AND (:gender IS NULL OR EXISTS (SELECT 1 FROM user_profiles report_filter_profile WHERE report_filter_profile.user_id=er.volunteer_user_id AND report_filter_profile.gender::text=:gender)) AND (:volunteer_status IS NULL OR EXISTS (SELECT 1 FROM users report_filter_user WHERE report_filter_user.id=er.volunteer_user_id AND report_filter_user.status::text=:volunteer_status)) WHERE {EVENT_STATUS}='COMPLETED' AND {EVENT_SCOPE} GROUP BY e.id ORDER BY completed_at DESC NULLS LAST,e.id DESC LIMIT 8""",
        params,
    )
    org_options = await _all(
        db,
        """SELECT o.id,o.name label FROM organizations o WHERE o.status='ACTIVE' AND (:scope_role='ADMIN' OR (:scope_role='CLUSTER_COORDINATOR' AND EXISTS (SELECT 1 FROM organization_coordinator_assignments a WHERE a.organization_id=o.id AND a.user_id=:scope_user_id AND a.is_active)) OR (:scope_role='DZONGKHAG_COORDINATOR' AND EXISTS (SELECT 1 FROM event_organizations eo JOIN event_reporting_dzongkhags ed ON ed.event_id=eo.event_id JOIN administrative_area_coordinator_assignments a ON a.administrative_area_id=ed.dzongkhag_id WHERE eo.organization_id=o.id AND a.user_id=:scope_user_id AND a.is_active))) ORDER BY o.name""",
        params,
    )
    dz_options = await _all(
        db,
        """SELECT l.id,l.name label FROM locations l JOIN location_types lt ON lt.id=l.location_type_id WHERE lt.code='DZONGKHAG' AND l.is_active AND (:scope_role='ADMIN' OR (:scope_role='DZONGKHAG_COORDINATOR' AND EXISTS (SELECT 1 FROM administrative_area_coordinator_assignments a WHERE a.administrative_area_id=l.id AND a.user_id=:scope_user_id AND a.is_active)) OR (:scope_role='CLUSTER_COORDINATOR' AND EXISTS (SELECT 1 FROM events e JOIN event_reporting_dzongkhags ed ON ed.event_id=e.id JOIN event_organizations eo ON eo.event_id=e.id JOIN organization_coordinator_assignments a ON a.organization_id=eo.organization_id WHERE ed.dzongkhag_id=l.id AND a.user_id=:scope_user_id AND a.is_active))) ORDER BY l.sort_order,l.name""",
        params,
    )
    event_type_options = await _all(
        db,
        "SELECT id,name label FROM event_types WHERE is_active ORDER BY name",
        params,
    )
    organization_type_options = await _all(
        db,
        "SELECT id,name label FROM organization_types WHERE is_active ORDER BY name",
        params,
    )
    verified_achievements = []
    verified_achievement_trends = []
    if scope.actor is not None:
        from sqlalchemy import DateTime, cast, func, select

        from app.modules.portfolio_records.models import (
            AchievementCategory,
            PortfolioRecord,
        )
        from app.modules.portfolio_records.repositories import visible
        from app.modules.skills.models.skill import Skill
        from app.modules.users.models import User, UserProfile

        achievement_owners = select(User.id).outerjoin(
            UserProfile, UserProfile.user_id == User.id
        )
        if filters.gender:
            achievement_owners = achievement_owners.where(
                UserProfile.gender == filters.gender
            )
        if filters.volunteer_status:
            achievement_owners = achievement_owners.where(
                User.status == filters.volunteer_status
            )

        verified_scope = visible(scope.actor, owner=False).where(
            PortfolioRecord.status == "APPROVED",
            PortfolioRecord.verification_required.is_(True),
            PortfolioRecord.achieved_on >= filters.date_from
            if filters.date_from
            else True,
            PortfolioRecord.achieved_on <= filters.date_to if filters.date_to else True,
            PortfolioRecord.user_id.in_(achievement_owners),
        )
        verified_achievements = list(
            (
                await db.execute(
                    select(
                        func.coalesce(Skill.name, AchievementCategory.name).label(
                            "label"
                        ),
                        func.count(PortfolioRecord.id).label("value"),
                    )
                    .select_from(PortfolioRecord)
                    .outerjoin(Skill, Skill.id == PortfolioRecord.skill_id)
                    .outerjoin(
                        AchievementCategory,
                        AchievementCategory.id == PortfolioRecord.category_id,
                    )
                    .where(
                        PortfolioRecord.id.in_(
                            verified_scope.with_only_columns(PortfolioRecord.id)
                        )
                    )
                    .group_by(Skill.name, AchievementCategory.name)
                    .order_by(func.count(PortfolioRecord.id).desc())
                    .limit(10)
                )
            ).mappings()
        )
        achievement_unit, achievement_label = {
            "daily": ("day", "DD Mon"),
            "weekly": ("week", "DD Mon"),
            "monthly": ("day", "DD Mon"),
            "yearly": ("month", "Mon"),
        }[filters.period]
        achievement_bucket = func.date_trunc(
            achievement_unit, cast(PortfolioRecord.achieved_on, DateTime)
        )
        verified_achievement_trends = list(
            (
                await db.execute(
                    select(
                        func.to_char(achievement_bucket, achievement_label).label(
                            "period"
                        ),
                        func.count(PortfolioRecord.id)
                        .filter(PortfolioRecord.kind == "SKILL")
                        .label("skills"),
                        func.count(PortfolioRecord.id)
                        .filter(PortfolioRecord.kind == "ACHIEVEMENT")
                        .label("achievements"),
                    )
                    .where(
                        PortfolioRecord.id.in_(
                            verified_scope.with_only_columns(PortfolioRecord.id)
                        ),
                        PortfolioRecord.achieved_on.is_not(None),
                    )
                    .group_by(achievement_bucket)
                    .order_by(achievement_bucket)
                )
            ).mappings()
        )
    return ReportsOverview(
        filters=filters,
        metrics=metrics,
        volunteer_growth_trends=[VolunteerTrendPoint(**r) for r in volunteer_growth],
        top_volunteers=[TopVolunteerPoint(**r) for r in top_volunteers],
        trends=[TrendPoint(**r) for r in trends],
        events_by_category=[BreakdownPoint(**r) for r in categories],
        top_organizations=[BreakdownPoint(**r) for r in top_orgs],
        school_attendance_rates=[BreakdownPoint(**r) for r in school_attendance_rates],
        top_dzongkhags=[BreakdownPoint(**r) for r in top_dz],
        reports_by_organization=[BreakdownPoint(**r) for r in reports_by_org],
        reports_by_dzongkhag=[BreakdownPoint(**r) for r in reports_by_dz],
        submission_trends=[TrendPoint(**r) for r in submission_trends],
        participation_frequency=[BreakdownPoint(**r) for r in participation_frequency],
        participation_by_gender=[BreakdownPoint(**r) for r in participation_by_gender],
        volunteers_by_gender=[BreakdownPoint(**r) for r in volunteers_by_gender],
        gender_participation_trends=[
            GenderTrendPoint(**r) for r in gender_participation_trends
        ],
        event_participation_by_gender=[
            EventGenderPoint(**r) for r in event_participation_by_gender
        ],
        verified_achievements=[
            BreakdownPoint(**dict(r)) for r in verified_achievements
        ],
        verified_achievement_trends=[
            AchievementTrendPoint(**dict(r)) for r in verified_achievement_trends
        ],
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
            organization_types=[ReportOption(**r) for r in organization_type_options],
        ),
    )


async def rows(
    db: AsyncSession,
    kind: Literal[
        "volunteers",
        "events",
        "schools",
        "skills",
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
    if kind in {"dzongkhags", "consolidated"}:
        return await consolidated_document_rows(
            db,
            kind,
            pagination,
            filters=filters,
            search=search,
            scope=scope,
        )
    if kind == "schools":
        params = {
            **_params(filters, scope),
            "pattern": pattern,
            "limit": pagination.page_size,
            "offset": pagination.offset,
        }
        from_sql = f"""FROM organizations o JOIN event_organizations eo ON eo.organization_id=o.id
          JOIN events e ON e.id=eo.event_id
          LEFT JOIN event_registrations er ON er.event_id=e.id AND er.status='REGISTERED' AND (:gender IS NULL OR EXISTS (SELECT 1 FROM user_profiles report_filter_profile WHERE report_filter_profile.user_id=er.volunteer_user_id AND report_filter_profile.gender::text=:gender)) AND (:volunteer_status IS NULL OR EXISTS (SELECT 1 FROM users report_filter_user WHERE report_filter_user.id=er.volunteer_user_id AND report_filter_user.status::text=:volunteer_status))
          WHERE {EVENT_SCOPE} AND o.name ILIKE :pattern ESCAPE '\\'"""
        grouped = "o.id,o.name"
        total = int(
            await db.scalar(
                _statement(
                    f"SELECT count(*) FROM (SELECT o.id {from_sql} GROUP BY {grouped}) q"
                ),
                params,
            )
            or 0
        )
        data = await _all(
            db,
            f"""SELECT o.id,o.name AS primary, count(DISTINCT e.id)::float events,
          count(DISTINCT e.id) FILTER (WHERE {EVENT_STATUS}='COMPLETED')::float completed_events,
          count(DISTINCT er.id)::float registered_volunteers,
          count(DISTINCT er.id) FILTER (WHERE er.attendance_status='PRESENT' AND (NOT attendance_review_required OR attendance_review_resolved))::float verified_attendance,
          CASE WHEN count(DISTINCT er.id)=0 THEN 0 ELSE round(count(DISTINCT er.id) FILTER (WHERE er.attendance_status='PRESENT' AND (NOT attendance_review_required OR attendance_review_resolved))*100.0/count(DISTINCT er.id),1) END attendance_rate
          {from_sql} GROUP BY {grouped} ORDER BY events {direction},o.name LIMIT :limit OFFSET :offset""",
            params,
        )
        return _page_rows(data, total, pagination), _page_meta(total, pagination)
    if kind == "skills":
        if scope.actor is None:
            raise ValueError("A reporting actor is required for verified achievements")
        from sqlalchemy import or_
        from sqlalchemy.orm import aliased

        from app.modules.portfolio_records.models import (
            AchievementCategory,
            PortfolioRecord,
        )
        from app.modules.portfolio_records.repositories import visible
        from app.modules.skills.models.skill import Skill
        from app.modules.users.models.user import User

        RecordOwner = aliased(User)

        record_query = (
            visible(scope.actor, owner=False)
            .where(
                PortfolioRecord.status == "APPROVED",
                PortfolioRecord.verification_required.is_(True),
                PortfolioRecord.achieved_on >= filters.date_from
                if filters.date_from
                else True,
                PortfolioRecord.achieved_on <= filters.date_to
                if filters.date_to
                else True,
            )
            .outerjoin(Skill, Skill.id == PortfolioRecord.skill_id)
            .outerjoin(
                AchievementCategory,
                AchievementCategory.id == PortfolioRecord.category_id,
            )
            .join(RecordOwner, RecordOwner.id == PortfolioRecord.user_id)
            .where(
                or_(
                    PortfolioRecord.title.ilike(pattern),
                    Skill.name.ilike(pattern),
                    AchievementCategory.name.ilike(pattern),
                    RecordOwner.username.ilike(pattern),
                )
            )
        )
        records = list(
            (
                await db.execute(
                    record_query.add_columns(
                        RecordOwner.username.label("owner")
                    ).order_by(
                        PortfolioRecord.achieved_on.desc().nullslast(),
                        PortfolioRecord.id,
                    )
                )
            ).all()
        )
        result_rows = [
            ReportRow(
                id=r.id,
                primary=r.title,
                secondary=f"{r.kind.title()} · {owner} · verified record",
                status="VERIFIED",
                values={
                    "type": r.kind.title(),
                    "achieved_on": r.achieved_on.isoformat() if r.achieved_on else None,
                    "user_id": str(r.user_id),
                },
                actions=[],
            )
            for r, owner in records
        ]
        certs = await _all(
            db,
            f"""SELECT c.id,e.id event_id,e.title primary,'Certificate · '||coalesce(up.full_name,u.username,'Volunteer') secondary,
          'ISSUED' status,to_char(c.issued_at AT TIME ZONE 'Asia/Thimphu','YYYY-MM-DD') issued_on
          FROM event_certificates c JOIN events e ON e.id=c.event_id
          JOIN users u ON u.id=c.volunteer_user_id LEFT JOIN user_profiles up ON up.user_id=u.id
          WHERE c.status='ISSUED' AND {EVENT_SCOPE.replace(EVENT_START_DATE, CERTIFICATE_ISSUED_DATE)} AND (e.title ILIKE :pattern ESCAPE '\\' OR coalesce(up.full_name,u.username) ILIKE :pattern ESCAPE '\\')
          ORDER BY c.issued_at DESC""",
            {**_params(filters, scope), "pattern": pattern},
        )
        result_rows.extend(
            ReportRow(
                id=c["id"],
                primary=c["primary"],
                secondary=c["secondary"],
                status=c["status"],
                values={
                    "type": "Certificate",
                    "achieved_on": c["issued_on"],
                    "event_id": str(c["event_id"]),
                },
                actions=[],
            )
            for c in certs
        )
        result_rows.sort(
            key=lambda r: str(r.values.get("achieved_on") or ""), reverse=True
        )
        total = len(result_rows)
        start = pagination.offset
        return result_rows[start : start + pagination.page_size], _page_meta(
            total, pagination
        )
    queries = {
        "volunteers": (
            f"""FROM users u LEFT JOIN user_profiles up ON up.user_id=u.id LEFT JOIN event_registrations er ON er.volunteer_user_id=u.id AND er.status='REGISTERED' AND (:gender IS NULL OR EXISTS (SELECT 1 FROM user_profiles report_filter_profile WHERE report_filter_profile.user_id=er.volunteer_user_id AND report_filter_profile.gender::text=:gender)) AND (:volunteer_status IS NULL OR EXISTS (SELECT 1 FROM users report_filter_user WHERE report_filter_user.id=er.volunteer_user_id AND report_filter_user.status::text=:volunteer_status)) AND er.event_id IN (SELECT e.id FROM events e WHERE {EVENT_SCOPE}) WHERE u.volunteer_enrolled_at IS NOT NULL AND u.deleted_at IS NULL AND (:gender IS NULL OR up.gender::text=:gender) AND (:volunteer_status IS NULL OR u.status::text=:volunteer_status) AND (:scope_role='ADMIN' OR er.id IS NOT NULL) AND (coalesce(up.full_name,u.username) ILIKE :pattern ESCAPE '\\' OR u.email ILIKE :pattern ESCAPE '\\')""",
            "u.id,coalesce(up.full_name,u.username) AS \"primary\",u.email secondary,u.status::text status,count(DISTINCT er.event_id)::float events,count(DISTINCT er.event_id) FILTER (WHERE er.attendance_status='PRESENT' AND (NOT attendance_review_required OR attendance_review_resolved))::float attendance,max(er.registered_at)::text last_participation",
            "u.id,up.full_name,u.username,u.email,u.status",
            '"primary"',
        ),
        "events": (
            f"""FROM events e JOIN event_types et ON et.id=e.event_type_id LEFT JOIN event_registrations er ON er.event_id=e.id AND er.status='REGISTERED' AND (:gender IS NULL OR EXISTS (SELECT 1 FROM user_profiles report_filter_profile WHERE report_filter_profile.user_id=er.volunteer_user_id AND report_filter_profile.gender::text=:gender)) AND (:volunteer_status IS NULL OR EXISTS (SELECT 1 FROM users report_filter_user WHERE report_filter_user.id=er.volunteer_user_id AND report_filter_user.status::text=:volunteer_status)) LEFT JOIN user_profiles participant_profile ON participant_profile.user_id=er.volunteer_user_id LEFT JOIN event_reports rep ON rep.event_id=e.id LEFT JOIN event_report_files rf ON rf.report_id=rep.id LEFT JOIN event_organizations eo ON eo.event_id=e.id LEFT JOIN organizations o ON o.id=eo.organization_id LEFT JOIN event_reporting_dzongkhags ed ON ed.event_id=e.id LEFT JOIN locations l ON l.id=ed.dzongkhag_id WHERE {EVENT_SCOPE} AND (e.title ILIKE :pattern ESCAPE '\\' OR et.name ILIKE :pattern ESCAPE '\\' OR coalesce(o.name,'') ILIKE :pattern ESCAPE '\\')""",
            f"e.id,rep.id report_id,e.title AS \"primary\",coalesce(string_agg(DISTINCT o.name,', ' ORDER BY o.name),'') secondary,coalesce(rep.status,'NOT_STARTED') status,rep.workflow_stage,{EVENT_STATUS} event_status,to_char(e.start_at AT TIME ZONE 'Asia/Thimphu','FMDD Mon YYYY, HH12:MI AM') event_date,coalesce(string_agg(DISTINCT l.name,', ' ORDER BY l.name),'') dzongkhag,count(DISTINCT er.id)::float registered_volunteers,count(DISTINCT er.id) FILTER (WHERE er.attendance_status='PRESENT' AND (NOT attendance_review_required OR attendance_review_resolved))::float verified_participants,count(DISTINCT er.volunteer_user_id) FILTER (WHERE er.attendance_status='PRESENT' AND (NOT attendance_review_required OR attendance_review_resolved) AND participant_profile.gender='MALE')::float male_participants,count(DISTINCT er.volunteer_user_id) FILTER (WHERE er.attendance_status='PRESENT' AND (NOT attendance_review_required OR attendance_review_resolved) AND participant_profile.gender='FEMALE')::float female_participants,left(regexp_replace(rep.event_summary,'<[^>]+>','','g'),160) activities,left(regexp_replace(coalesce(nullif(rep.activity_key_outcomes,''),rep.results_challenges),'<[^>]+>','','g'),160) outcomes,left(regexp_replace(coalesce(nullif(rep.challenges_risks,''),rep.results_challenges),'<[^>]+>','','g'),160) challenges,left(regexp_replace(coalesce(nullif(rep.upcoming_plans,''),rep.opportunities),'<[^>]+>','','g'),160) recommendations,count(DISTINCT rf.file_id)::float attachments,rep.review_comment,to_char(rep.submitted_at AT TIME ZONE 'Asia/Thimphu','FMDD Mon YYYY, HH12:MI AM') submitted_at",
            "e.id,e.title,e.status,e.start_at,e.end_at,rep.id,rep.status,rep.workflow_stage,rep.event_summary,rep.activity_key_outcomes,rep.results_challenges,rep.challenges_risks,rep.upcoming_plans,rep.opportunities,rep.review_comment,rep.submitted_at",
            "e.start_at",
        ),
        "clusters": (
            f"""FROM event_reports rep JOIN events e ON e.id=rep.event_id JOIN users u ON u.id=rep.submitted_by_user_id LEFT JOIN user_profiles up ON up.user_id=u.id JOIN event_organizations eo ON eo.event_id=e.id JOIN organizations o ON o.id=eo.organization_id LEFT JOIN event_registrations er ON er.event_id=e.id AND er.status='REGISTERED' AND (:gender IS NULL OR EXISTS (SELECT 1 FROM user_profiles report_filter_profile WHERE report_filter_profile.user_id=er.volunteer_user_id AND report_filter_profile.gender::text=:gender)) AND (:volunteer_status IS NULL OR EXISTS (SELECT 1 FROM users report_filter_user WHERE report_filter_user.id=er.volunteer_user_id AND report_filter_user.status::text=:volunteer_status)) LEFT JOIN event_report_files rf ON rf.report_id=rep.id WHERE {EVENT_SCOPE} AND rep.status<>'DRAFT' AND (:report_status IS NULL OR rep.status=:report_status) AND (e.title ILIKE :pattern ESCAPE '\\' OR o.name ILIKE :pattern ESCAPE '\\' OR coalesce(up.full_name,u.username) ILIKE :pattern ESCAPE '\\')""",
            "e.id,rep.id report_id,string_agg(DISTINCT o.name,', ' ORDER BY o.name) AS \"primary\",e.title secondary,rep.status,rep.workflow_stage,to_char(e.start_at AT TIME ZONE 'Asia/Thimphu','FMDD Mon YYYY, HH12:MI AM') event_date,count(DISTINCT er.id) FILTER (WHERE er.attendance_status='PRESENT' AND (NOT attendance_review_required OR attendance_review_resolved))::float verified_participants,left(regexp_replace(rep.event_summary,'<[^>]+>','','g'),160) activities,left(regexp_replace(coalesce(nullif(rep.activity_key_outcomes,''),rep.results_challenges),'<[^>]+>','','g'),160) outcomes,left(regexp_replace(coalesce(nullif(rep.challenges_risks,''),rep.results_challenges),'<[^>]+>','','g'),160) challenges,left(regexp_replace(coalesce(nullif(rep.upcoming_plans,''),rep.opportunities),'<[^>]+>','','g'),160) recommendations,count(DISTINCT rf.file_id)::float attachments,to_char(rep.submitted_at AT TIME ZONE 'Asia/Thimphu','FMDD Mon YYYY, HH12:MI AM') submitted_at,rep.review_comment",
            "e.id,rep.id,e.title,e.start_at,rep.status,rep.workflow_stage,rep.event_summary,rep.activity_key_outcomes,rep.results_challenges,rep.challenges_risks,rep.upcoming_plans,rep.opportunities,rep.submitted_at,rep.review_comment",
            "rep.submitted_at",
        ),
        "submissions": (
            f"""FROM event_reports rep JOIN events e ON e.id=rep.event_id JOIN users u ON u.id=rep.submitted_by_user_id LEFT JOIN user_profiles up ON up.user_id=u.id LEFT JOIN event_registrations er ON er.event_id=e.id AND er.status='REGISTERED' AND (:gender IS NULL OR EXISTS (SELECT 1 FROM user_profiles report_filter_profile WHERE report_filter_profile.user_id=er.volunteer_user_id AND report_filter_profile.gender::text=:gender)) AND (:volunteer_status IS NULL OR EXISTS (SELECT 1 FROM users report_filter_user WHERE report_filter_user.id=er.volunteer_user_id AND report_filter_user.status::text=:volunteer_status)) WHERE {EVENT_SCOPE} AND rep.status<>'DRAFT' AND (:report_status IS NULL OR rep.status=:report_status) AND (e.title ILIKE :pattern ESCAPE '\\' OR coalesce(up.full_name,u.username) ILIKE :pattern ESCAPE '\\')""",
            "e.id,rep.id report_id,e.title AS \"primary\",coalesce(up.full_name,u.username) secondary,rep.status,rep.workflow_stage,count(DISTINCT er.id) FILTER (WHERE er.attendance_status='PRESENT' AND (NOT attendance_review_required OR attendance_review_resolved))::float participation,rep.submitted_at::text submitted_at",
            "e.id,rep.id,e.title,up.full_name,u.username,rep.status,rep.workflow_stage,rep.submitted_at",
            "rep.submitted_at",
        ),
    }
    queries["mine"] = (
        f"""FROM event_reports rep JOIN events e ON e.id=rep.event_id JOIN users u ON u.id=rep.submitted_by_user_id LEFT JOIN user_profiles up ON up.user_id=u.id LEFT JOIN event_registrations er ON er.event_id=e.id AND er.status='REGISTERED' AND (:gender IS NULL OR EXISTS (SELECT 1 FROM user_profiles report_filter_profile WHERE report_filter_profile.user_id=er.volunteer_user_id AND report_filter_profile.gender::text=:gender)) AND (:volunteer_status IS NULL OR EXISTS (SELECT 1 FROM users report_filter_user WHERE report_filter_user.id=er.volunteer_user_id AND report_filter_user.status::text=:volunteer_status)) WHERE {EVENT_SCOPE} AND rep.submitted_by_user_id=:scope_user_id AND (:report_status IS NULL OR rep.status=:report_status) AND (e.title ILIKE :pattern ESCAPE '\\' OR coalesce(up.full_name,u.username) ILIKE :pattern ESCAPE '\\')""",
        "e.id,rep.id report_id,e.title AS \"primary\",coalesce(up.full_name,u.username) secondary,rep.status,rep.workflow_stage,count(DISTINCT er.id) FILTER (WHERE er.attendance_status='PRESENT' AND (NOT attendance_review_required OR attendance_review_resolved))::float participation,rep.submitted_at::text submitted_at",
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


async def consolidated_document_rows(
    db: AsyncSession,
    kind: Literal["dzongkhags", "consolidated"],
    pagination: PaginationParams,
    *,
    filters: ReportFilters,
    search: str | None,
    scope: ReportScope,
) -> tuple[list[ReportRow], PaginationMeta]:
    del kind
    params = {
        **_params(filters, scope),
        "pattern": search_pattern(search),
        "limit": pagination.page_size,
        "offset": pagination.offset,
    }
    where = """
      (:date_from IS NULL OR cr.date_to >= :date_from)
      AND (:date_to IS NULL OR cr.date_from <= :date_to)
      AND (:dzongkhag_id IS NULL OR cr.dzongkhag_id=:dzongkhag_id)
      AND (:organization_id IS NULL OR EXISTS (
        SELECT 1 FROM consolidated_report_sources filter_src
        JOIN event_reports filter_rep
          ON filter_rep.id=filter_src.event_report_id
        JOIN event_organizations filter_eo
          ON filter_eo.event_id=filter_rep.event_id
        WHERE filter_src.consolidated_report_id=cr.id
          AND filter_eo.organization_id=:organization_id
      ))
      AND (:organization_type_id IS NULL OR EXISTS (
        SELECT 1 FROM consolidated_report_sources filter_src
        JOIN event_reports filter_rep
          ON filter_rep.id=filter_src.event_report_id
        JOIN event_organizations filter_eo
          ON filter_eo.event_id=filter_rep.event_id
        JOIN organizations filter_org ON filter_org.id=filter_eo.organization_id
        WHERE filter_src.consolidated_report_id=cr.id
          AND filter_org.organization_type_id=:organization_type_id
      ))
      AND (:report_status IS NULL OR cr.status=:report_status)
      AND (:gender IS NULL OR EXISTS (
        SELECT 1 FROM consolidated_report_sources filter_src
        JOIN event_reports filter_rep
          ON filter_rep.id=filter_src.event_report_id
        JOIN event_registrations filter_er
          ON filter_er.event_id=filter_rep.event_id
        JOIN user_profiles filter_profile
          ON filter_profile.user_id=filter_er.volunteer_user_id
        WHERE filter_src.consolidated_report_id=cr.id
          AND filter_er.status='REGISTERED'
          AND filter_profile.gender::text=:gender
      ))
      AND (:volunteer_status IS NULL OR EXISTS (
        SELECT 1 FROM consolidated_report_sources filter_src
        JOIN event_reports filter_rep
          ON filter_rep.id=filter_src.event_report_id
        JOIN event_registrations filter_er
          ON filter_er.event_id=filter_rep.event_id
        JOIN users filter_user
          ON filter_user.id=filter_er.volunteer_user_id
        WHERE filter_src.consolidated_report_id=cr.id
          AND filter_er.status='REGISTERED'
          AND filter_user.status::text=:volunteer_status
      ))
      AND (:event_type_id IS NULL OR EXISTS (
        SELECT 1 FROM consolidated_report_sources filter_src
        JOIN event_reports filter_rep
          ON filter_rep.id=filter_src.event_report_id
        JOIN events filter_event ON filter_event.id=filter_rep.event_id
        WHERE filter_src.consolidated_report_id=cr.id
          AND filter_event.event_type_id=:event_type_id
      ))
      AND (:event_status IS NULL OR EXISTS (
        SELECT 1 FROM consolidated_report_sources filter_src
        JOIN event_reports filter_rep
          ON filter_rep.id=filter_src.event_report_id
        JOIN events filter_event ON filter_event.id=filter_rep.event_id
        WHERE filter_src.consolidated_report_id=cr.id
          AND filter_event.status=:event_status
      ))
      AND (cr.title ILIKE :pattern ESCAPE '\\' OR l.name ILIKE :pattern ESCAPE '\\')
      AND (
        (:scope_role='ADMIN' AND cr.status<>'DRAFT')
        OR (
          :scope_role='DZONGKHAG_COORDINATOR'
          AND EXISTS (
            SELECT 1 FROM administrative_area_coordinator_assignments a
            WHERE a.user_id=:scope_user_id
              AND a.administrative_area_id=cr.dzongkhag_id
              AND a.is_active
          )
        )
      )
    """
    total = int(
        (
            await db.scalar(
                _statement(
                    f"SELECT count(*) FROM consolidated_reports cr "
                    f"JOIN locations l ON l.id=cr.dzongkhag_id WHERE {where}"
                ),
                params,
            )
        )
        or 0
    )
    data = await _all(
        db,
        f"""
        SELECT cr.id,cr.id report_id,cr.title AS "primary",l.name secondary,
          cr.status,to_char(cr.date_from,'FMDD Mon YYYY') || ' – ' ||
            to_char(cr.date_to,'FMDD Mon YYYY') period,
          count(DISTINCT src.event_report_id)::float source_reports,
          left(cr.activities,160) activities,left(cr.achievements,160) achievements,
          left(cr.challenges,160) challenges,left(cr.recommendations,160) recommendations,
          to_char(cr.submitted_at AT TIME ZONE 'Asia/Thimphu',
            'FMDD Mon YYYY, HH12:MI AM') submitted_at,
          cr.review_comment
        FROM consolidated_reports cr
        JOIN locations l ON l.id=cr.dzongkhag_id
        LEFT JOIN consolidated_report_sources src
          ON src.consolidated_report_id=cr.id
        WHERE {where}
        GROUP BY cr.id,l.name
        ORDER BY cr.updated_at DESC,cr.id DESC
        LIMIT :limit OFFSET :offset
        """,
        params,
    )
    rows = [
        ReportRow(
            id=row["id"],
            report_id=row["report_id"],
            primary=row["primary"],
            secondary=row["secondary"],
            status=row["status"],
            values={
                key: value
                for key, value in row.items()
                if key not in {"id", "report_id", "primary", "secondary", "status"}
            },
            actions=(
                ["APPROVE", "RETURN"]
                if scope.role == "ADMIN" and row["status"] == "SUBMITTED"
                else []
            ),
        )
        for row in data
    ]
    import math

    pages = math.ceil(total / pagination.page_size)
    return rows, PaginationMeta(
        page=pagination.page,
        page_size=pagination.page_size,
        total_items=total,
        total_pages=pages,
        has_next=pagination.page < pages,
        has_previous=pagination.page > 1,
    )
