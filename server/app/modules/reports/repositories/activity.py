"""Activity totals and evidence within a report scope."""

import uuid

from sqlalchemy import Uuid, bindparam
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.reports.repositories.queries import (
    EVENT_SCOPE,
    EVENT_START_DATE,
    EVENT_STATUS,
    ReportScope,
    _params,
    _statement,
    fetch_all,
    fetch_one,
)
from app.modules.reports.schemas.report import ReportFilters
from app.modules.service_hours.services.admin_credit import COUNTED_HOURS_SQL


async def activity_summary(
    db: AsyncSession, filters: ReportFilters, scope: ReportScope
) -> dict:
    params = _params(filters, scope)
    return await fetch_one(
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
            WHERE rep.status='RETURNED') pending_reports,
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
            WHERE sh.status='VERIFIED' AND {EVENT_SCOPE} AND {COUNTED_HOURS_SQL}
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
    return await fetch_all(
        db,
        f"""
        SELECT e.id, {EVENT_START_DATE} AS day, count(*) OVER () AS total,
          coalesce(rep.status, 'NOT_STARTED') AS status, rep.workflow_stage,
          EXISTS (SELECT 1 FROM event_report_files f WHERE f.report_id=rep.id) AS has_annex,
          nullif(trim(regexp_replace(rep.event_summary, '<[^>]+>', '', 'g')), '') IS NOT NULL AS has_summary,
          nullif(trim(regexp_replace(rep.activity_key_outcomes, '<[^>]+>', '', 'g')), '') IS NOT NULL AS has_outcomes,
          CASE WHEN rep.status IN ('SUBMITTED','APPROVED') THEN left(rep.activity_key_outcomes, 1800) END AS outcomes,
          CASE WHEN rep.status IN ('SUBMITTED','APPROVED') THEN left(rep.challenges_risks, 1800) END AS challenges,
          CASE WHEN rep.status IN ('SUBMITTED','APPROVED') THEN left(rep.upcoming_plans, 1800) END AS upcoming_plans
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
    return await fetch_all(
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
