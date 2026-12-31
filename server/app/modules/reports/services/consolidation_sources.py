import uuid
from datetime import date, datetime
from typing import Any
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy import Date, Uuid, bindparam, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import BindParameter, TextClause

from app.modules.onboarding.services.common import WorkflowActor
from app.modules.reports.models import ConsolidatedReport
from app.modules.reports.schemas.report import (
    ConsolidatedReportRead,
    ConsolidatedSource,
    ConsolidatedStats,
)

THIMPHU = ZoneInfo("Asia/Thimphu")


NARRATIVE = ("activities", "achievements", "challenges", "recommendations")


def today_in_thimphu() -> date:
    return datetime.now(THIMPHU).date()


def _statement(sql: str) -> TextClause:
    typed: list[BindParameter[Any]] = []
    if ":date_from" in sql:
        typed.append(bindparam("date_from", type_=Date()))
    if ":date_to" in sql:
        typed.append(bindparam("date_to", type_=Date()))
    if ":dzongkhag_id" in sql:
        typed.append(bindparam("dzongkhag_id", type_=Uuid()))
    if ":user_id" in sql:
        typed.append(bindparam("user_id", type_=Uuid()))
    if ":report_id" in sql:
        typed.append(bindparam("report_id", type_=Uuid()))
    return text(sql).bindparams(*typed)


def require_dzongkhag(actor: WorkflowActor) -> None:
    if "DZONGKHAG_COORDINATOR" not in actor.roles or "ADMIN" in actor.roles:
        raise HTTPException(403, "Only a Dzongkhag Coordinator can prepare this report")


async def assigned(
    db: AsyncSession, user_id: uuid.UUID, dzongkhag_id: uuid.UUID
) -> bool:
    return bool(
        await db.scalar(
            _statement(
                """
                SELECT EXISTS (
                  SELECT 1 FROM administrative_area_coordinator_assignments
                  WHERE user_id=:user_id AND administrative_area_id=:dzongkhag_id
                    AND is_active
                )
                """
            ),
            {"user_id": user_id, "dzongkhag_id": dzongkhag_id},
        )
    )


async def dzongkhag_name(db: AsyncSession, dzongkhag_id: uuid.UUID) -> str:
    name = await db.scalar(
        _statement("SELECT name FROM locations WHERE id=:dzongkhag_id"),
        {"dzongkhag_id": dzongkhag_id},
    )
    if name is None:
        raise HTTPException(422, "Choose a Dzongkhag")
    return str(name)


async def bundle(
    db: AsyncSession, dzongkhag_id: uuid.UUID, date_from: date, date_to: date
) -> tuple[ConsolidatedStats, list[ConsolidatedSource], list[uuid.UUID]]:
    rows = [
        dict(row)
        for row in (
            await db.execute(
                _statement(
                    """
                    SELECT rep.id report_id, e.id event_id, e.title event_title, rep.status,
                      coalesce(string_agg(DISTINCT o.name, ', ' ORDER BY o.name), '') organization,
                      to_char(e.start_at AT TIME ZONE 'Asia/Thimphu', 'FMDD Mon YYYY') event_date,
                      count(DISTINCT er.id) FILTER (
                        WHERE er.status='REGISTERED' AND er.attendance_status='PRESENT' AND (NOT attendance_review_required OR attendance_review_resolved)
                      ) verified_participants
                    FROM event_reports rep
                    JOIN events e ON e.id=rep.event_id
                    JOIN event_reporting_dzongkhags ed
                      ON ed.event_id=e.id AND ed.dzongkhag_id=:dzongkhag_id
                    LEFT JOIN event_organizations eo ON eo.event_id=e.id
                    LEFT JOIN organizations o ON o.id=eo.organization_id
                    LEFT JOIN event_registrations er ON er.event_id=e.id
                    WHERE e.start_at::date >= :date_from AND e.start_at::date <= :date_to
                      AND rep.status IN ('SUBMITTED','APPROVED')
                    GROUP BY rep.id, e.id, e.title, e.start_at, rep.status
                    ORDER BY e.start_at, e.title
                    """
                ),
                {
                    "dzongkhag_id": dzongkhag_id,
                    "date_from": date_from,
                    "date_to": date_to,
                },
            )
        ).mappings()
    ]
    sources = [
        ConsolidatedSource(
            report_id=row["report_id"],
            event_id=row["event_id"],
            event_title=row["event_title"],
            organization=row["organization"],
            event_date=row["event_date"],
            verified_participants=int(row["verified_participants"] or 0),
            status=row["status"],
        )
        for row in rows
    ]
    summary = dict(
        (
            await db.execute(
                _statement(
                    """
                    WITH source_events AS (
                      SELECT DISTINCT e.id
                      FROM event_reports rep
                      JOIN events e ON e.id=rep.event_id
                      JOIN event_reporting_dzongkhags ed
                        ON ed.event_id=e.id AND ed.dzongkhag_id=:dzongkhag_id
                      WHERE e.start_at::date >= :date_from AND e.start_at::date <= :date_to
                        AND rep.status IN ('SUBMITTED','APPROVED')
                    )
                    SELECT
                      (SELECT count(*) FROM events e
                        JOIN event_reporting_dzongkhags ed
                          ON ed.event_id=e.id AND ed.dzongkhag_id=:dzongkhag_id
                        WHERE e.status='COMPLETED'
                          AND e.start_at::date >= :date_from
                          AND e.start_at::date <= :date_to) relevant_events,
                      (SELECT count(DISTINCT eo.organization_id)
                        FROM event_organizations eo
                        JOIN source_events s ON s.id=eo.event_id) reporting_schools,
                      (SELECT count(DISTINCT er.volunteer_user_id)
                        FROM event_registrations er
                        JOIN source_events s ON s.id=er.event_id
                        WHERE er.status='REGISTERED'
                          AND er.attendance_status='PRESENT' AND (NOT attendance_review_required OR attendance_review_resolved)) unique_participants,
                      (SELECT count(*) FROM event_registrations er
                        JOIN source_events s ON s.id=er.event_id
                        WHERE er.status='REGISTERED'
                          AND er.attendance_status='PRESENT' AND (NOT attendance_review_required OR attendance_review_resolved)) verified_attendance,
                      (SELECT count(*) FROM source_events) source_reports
                    """
                ),
                {
                    "dzongkhag_id": dzongkhag_id,
                    "date_from": date_from,
                    "date_to": date_to,
                },
            )
        )
        .mappings()
        .one()
    )
    stats = ConsolidatedStats(
        relevant_events=int(summary["relevant_events"] or 0),
        reporting_schools=int(summary["reporting_schools"] or 0),
        unique_participants=int(summary["unique_participants"] or 0),
        verified_attendance=int(summary["verified_attendance"] or 0),
        source_reports=int(summary["source_reports"] or 0),
    )
    return stats, sources, [source.report_id for source in sources]


async def stored_bundle(
    db: AsyncSession, report_id: uuid.UUID
) -> tuple[ConsolidatedStats, list[ConsolidatedSource]]:
    rows = await _all_stored_sources(db, report_id)
    sources = [ConsolidatedSource(**row) for row in rows]
    summary = dict(
        (
            await db.execute(
                _statement(
                    """
                    WITH source_events AS (
                      SELECT DISTINCT rep.event_id
                      FROM consolidated_report_sources src
                      JOIN event_reports rep ON rep.id=src.event_report_id
                      WHERE src.consolidated_report_id=:report_id
                    )
                    SELECT
                      (SELECT count(*) FROM source_events) relevant_events,
                      (SELECT count(DISTINCT eo.organization_id)
                        FROM event_organizations eo
                        JOIN source_events s ON s.event_id=eo.event_id) reporting_schools,
                      (SELECT count(DISTINCT er.volunteer_user_id)
                        FROM event_registrations er
                        JOIN source_events s ON s.event_id=er.event_id
                        WHERE er.status='REGISTERED'
                          AND er.attendance_status='PRESENT' AND (NOT attendance_review_required OR attendance_review_resolved)) unique_participants,
                      (SELECT count(*) FROM event_registrations er
                        JOIN source_events s ON s.event_id=er.event_id
                        WHERE er.status='REGISTERED'
                          AND er.attendance_status='PRESENT' AND (NOT attendance_review_required OR attendance_review_resolved)) verified_attendance,
                      (SELECT count(*) FROM consolidated_report_sources src
                        WHERE src.consolidated_report_id=:report_id) source_reports
                    """
                ),
                {"report_id": report_id},
            )
        )
        .mappings()
        .one()
    )
    return (
        ConsolidatedStats(
            relevant_events=int(summary["relevant_events"] or 0),
            reporting_schools=int(summary["reporting_schools"] or 0),
            unique_participants=int(summary["unique_participants"] or 0),
            verified_attendance=int(summary["verified_attendance"] or 0),
            source_reports=int(summary["source_reports"] or 0),
        ),
        sources,
    )


async def _all_stored_sources(
    db: AsyncSession, report_id: uuid.UUID
) -> list[dict[str, Any]]:
    return [
        dict(row)
        for row in (
            await db.execute(
                _statement(
                    """
                    SELECT rep.id report_id,e.id event_id,e.title event_title,
                      coalesce(string_agg(DISTINCT o.name, ', ' ORDER BY o.name), '') organization,
                      to_char(e.start_at AT TIME ZONE 'Asia/Thimphu',
                        'FMDD Mon YYYY') event_date,
                      count(DISTINCT er.id) FILTER (
                        WHERE er.status='REGISTERED'
                          AND er.attendance_status='PRESENT' AND (NOT attendance_review_required OR attendance_review_resolved)
                      ) verified_participants,
                      rep.status
                    FROM consolidated_report_sources src
                    JOIN event_reports rep ON rep.id=src.event_report_id
                    JOIN events e ON e.id=rep.event_id
                    LEFT JOIN event_organizations eo ON eo.event_id=e.id
                    LEFT JOIN organizations o ON o.id=eo.organization_id
                    LEFT JOIN event_registrations er ON er.event_id=e.id
                    WHERE src.consolidated_report_id=:report_id
                    GROUP BY rep.id,e.id,e.title,e.start_at,rep.status
                    ORDER BY e.start_at,e.title
                    """
                ),
                {"report_id": report_id},
            )
        ).mappings()
    ]


def read(
    report: ConsolidatedReport,
    name: str,
    stats: ConsolidatedStats,
    sources: list[ConsolidatedSource],
) -> ConsolidatedReportRead:
    return ConsolidatedReportRead(
        id=report.id,
        dzongkhag_id=report.dzongkhag_id,
        dzongkhag_name=name,
        title=report.title,
        date_from=report.date_from,
        date_to=report.date_to,
        activities=report.activities,
        achievements=report.achievements,
        challenges=report.challenges,
        recommendations=report.recommendations,
        remarks=report.remarks,
        status=report.status,
        review_comment=report.review_comment,
        submitted_at=report.submitted_at,
        stats=stats,
        sources=sources,
    )
