"""Shared SQL, filters and paging for reports."""

import uuid
from dataclasses import dataclass
from typing import Any, Literal

from sqlalchemy import Date, String, Uuid, bindparam, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import BindParameter, TextClause

from app.modules.reports.schemas.report import ReportFilters, ReportRow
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


async def fetch_one(db: AsyncSession, sql: str, params: dict) -> dict:
    return dict((await db.execute(_statement(sql), params)).mappings().one())


async def fetch_all(db: AsyncSession, sql: str, params: dict) -> list[dict]:
    return [dict(row) for row in (await db.execute(_statement(sql), params)).mappings()]


def page_meta(total: int, pagination: PaginationParams) -> PaginationMeta:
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


def page_rows(data: list[dict], total: int, pagination: PaginationParams):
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
