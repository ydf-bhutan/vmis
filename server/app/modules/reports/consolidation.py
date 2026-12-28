import uuid
from datetime import date, datetime
from typing import Any
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy import Date, Uuid, bindparam, delete, select, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import BindParameter, TextClause

from app.modules.audit.capture import capture
from app.modules.onboarding.services.common import WorkflowActor, emit, mutation
from app.modules.reports.models import ConsolidatedReport, ConsolidatedReportSource
from app.modules.reports.schemas import (
    ConsolidatedPreview,
    ConsolidatedReportInput,
    ConsolidatedReportRead,
    ConsolidatedSource,
    ConsolidatedStats,
)

THIMPHU = ZoneInfo("Asia/Thimphu")
NARRATIVE = ("activities", "achievements", "challenges", "recommendations")


def today_in_thimphu() -> date:
    return datetime.now(THIMPHU).date()


def decide_consolidated_status(status: str, role: str, action: str) -> str:
    if (
        action == "SUBMIT"
        and role == "DZONGKHAG_COORDINATOR"
        and status
        in {
            "DRAFT",
            "RETURNED",
        }
    ):
        return "SUBMITTED"
    if action == "RETURN" and role == "ADMIN" and status == "SUBMITTED":
        return "RETURNED"
    if action == "APPROVE" and role == "ADMIN" and status == "SUBMITTED":
        return "APPROVED"
    raise ValueError("This report cannot take that action")


def assert_submittable(
    *,
    submitting: bool,
    date_from: date,
    today: date,
    source_count: int,
    narrative: dict[str, str],
) -> None:
    if not submitting:
        return
    if date_from > today:
        raise ValueError("A future period has no completed activity to report")
    if source_count < 1:
        raise ValueError("Include at least one submitted school or cluster report")
    missing = [name for name in NARRATIVE if len(narrative[name].strip()) < 3]
    if missing:
        raise ValueError(
            "Complete the activities, achievements, challenges, and recommendations"
        )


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


def _require_dzongkhag(actor: WorkflowActor) -> None:
    if "DZONGKHAG_COORDINATOR" not in actor.roles or "ADMIN" in actor.roles:
        raise HTTPException(403, "Only a Dzongkhag Coordinator can prepare this report")


async def _assigned(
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


async def _dzongkhag_name(db: AsyncSession, dzongkhag_id: uuid.UUID) -> str:
    name = await db.scalar(
        _statement("SELECT name FROM locations WHERE id=:dzongkhag_id"),
        {"dzongkhag_id": dzongkhag_id},
    )
    if name is None:
        raise HTTPException(422, "Choose a Dzongkhag")
    return str(name)


async def _bundle(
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
                      AND rep.workflow_stage IN ('ADMIN_REVIEW','COMPLETE')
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
                        AND rep.workflow_stage IN ('ADMIN_REVIEW','COMPLETE')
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


async def _stored_bundle(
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


def _read(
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


async def preview_consolidated_report(
    db: AsyncSession,
    *,
    actor: WorkflowActor,
    dzongkhag_id: uuid.UUID,
    date_from: date,
    date_to: date,
) -> ConsolidatedPreview:
    _require_dzongkhag(actor)
    if date_from > date_to:
        raise HTTPException(422, "date_from must not be after date_to")
    if not await _assigned(db, actor.user_id, dzongkhag_id):
        raise HTTPException(403, "This Dzongkhag is outside your assignment")
    name = await _dzongkhag_name(db, dzongkhag_id)
    existing = await db.scalar(
        select(ConsolidatedReport).where(
            ConsolidatedReport.dzongkhag_id == dzongkhag_id,
            ConsolidatedReport.date_from == date_from,
            ConsolidatedReport.date_to == date_to,
        )
    )
    if existing and existing.status not in {"DRAFT", "RETURNED"}:
        stats, sources = await _stored_bundle(db, existing.id)
    else:
        stats, sources, _ids = await _bundle(db, dzongkhag_id, date_from, date_to)
    return ConsolidatedPreview(
        dzongkhag_id=dzongkhag_id,
        dzongkhag_name=name,
        date_from=date_from,
        date_to=date_to,
        existing_id=existing.id if existing else None,
        status=existing.status if existing else None,
        review_comment=existing.review_comment if existing else None,
        title=existing.title if existing else "",
        activities=existing.activities if existing else "",
        achievements=existing.achievements if existing else "",
        challenges=existing.challenges if existing else "",
        recommendations=existing.recommendations if existing else "",
        remarks=existing.remarks if existing else "",
        stats=stats,
        sources=sources,
    )


async def _replace_sources(
    db: AsyncSession, report_id: uuid.UUID, source_ids: list[uuid.UUID]
) -> None:
    await db.execute(
        delete(ConsolidatedReportSource).where(
            ConsolidatedReportSource.consolidated_report_id == report_id
        )
    )
    for source_id in source_ids:
        db.add(
            ConsolidatedReportSource(
                consolidated_report_id=report_id, event_report_id=source_id
            )
        )


async def save_consolidated_report(
    db: AsyncSession,
    data: ConsolidatedReportInput,
    actor: WorkflowActor,
    report_id: uuid.UUID | None = None,
) -> ConsolidatedReportRead:
    _require_dzongkhag(actor)
    if data.date_from > data.date_to:
        raise HTTPException(422, "date_from must not be after date_to")
    if not data.title.strip():
        raise HTTPException(422, "Enter a report title")
    if not await _assigned(db, actor.user_id, data.dzongkhag_id):
        raise HTTPException(403, "This Dzongkhag is outside your assignment")
    stats, sources, source_ids = await _bundle(
        db, data.dzongkhag_id, data.date_from, data.date_to
    )
    submitting = data.workflow_action == "SUBMIT"
    try:
        assert_submittable(
            submitting=submitting,
            date_from=data.date_from,
            today=today_in_thimphu(),
            source_count=len(source_ids),
            narrative={name: getattr(data, name) for name in NARRATIVE},
        )
    except ValueError as error:
        raise HTTPException(422, str(error)) from None
    name = await _dzongkhag_name(db, data.dzongkhag_id)
    async with mutation(db):
        if report_id is None:
            report = await db.scalar(
                select(ConsolidatedReport)
                .where(
                    ConsolidatedReport.dzongkhag_id == data.dzongkhag_id,
                    ConsolidatedReport.date_from == data.date_from,
                    ConsolidatedReport.date_to == data.date_to,
                )
                .with_for_update()
            )
            if report is None:
                report = ConsolidatedReport(
                    dzongkhag_id=data.dzongkhag_id,
                    submitted_by_user_id=actor.user_id,
                    title=data.title.strip(),
                    date_from=data.date_from,
                    date_to=data.date_to,
                    status="DRAFT",
                )
                db.add(report)
            elif report.submitted_by_user_id != actor.user_id:
                raise HTTPException(409, "This period already has a report owner")
            elif report.status not in {"DRAFT", "RETURNED"}:
                raise HTTPException(
                    409, "This period already has a report that cannot be edited"
                )
        else:
            report = await db.scalar(
                select(ConsolidatedReport)
                .where(ConsolidatedReport.id == report_id)
                .with_for_update()
            )
            if report is None:
                raise HTTPException(404, "Report not found")
            if report.submitted_by_user_id != actor.user_id or not await _assigned(
                db, actor.user_id, report.dzongkhag_id
            ):
                raise HTTPException(404, "Report not found")
            if report.status not in {"DRAFT", "RETURNED"}:
                raise HTTPException(
                    409, "Only a draft or returned report can be edited"
                )
        previous = report.status
        report.dzongkhag_id = data.dzongkhag_id
        report.title = data.title.strip()
        report.date_from = data.date_from
        report.date_to = data.date_to
        report.activities = data.activities.strip()
        report.achievements = data.achievements.strip()
        report.challenges = data.challenges.strip()
        report.recommendations = data.recommendations.strip()
        report.remarks = data.remarks.strip()
        if submitting:
            report.status = decide_consolidated_status(
                previous, "DZONGKHAG_COORDINATOR", "SUBMIT"
            )
            report.submitted_at = datetime.now(THIMPHU)
            report.review_comment = None
        await db.flush()
        await _replace_sources(db, report.id, source_ids)
        await emit(
            db,
            actor,
            "consolidated_report",
            report.id,
            "submit" if submitting else "save",
            data={"previous_status": previous, "status": report.status},
            recorder=capture,
        )
    return _read(report, name, stats, sources)


async def read_consolidated_report(
    db: AsyncSession, report_id: uuid.UUID, actor: WorkflowActor
) -> ConsolidatedReportRead:
    report = await db.get(ConsolidatedReport, report_id)
    if report is None:
        raise HTTPException(404, "Report not found")
    admin = "ADMIN" in actor.roles
    if not admin and not await _assigned(db, actor.user_id, report.dzongkhag_id):
        raise HTTPException(404, "Report not found")
    if admin and report.status == "DRAFT":
        raise HTTPException(404, "Report not found")
    name = await _dzongkhag_name(db, report.dzongkhag_id)
    stats, sources = await _stored_bundle(db, report.id)
    return _read(report, name, stats, sources)


async def review_consolidated_report(
    db: AsyncSession,
    report_id: uuid.UUID,
    action: str,
    comment: str | None,
    actor: WorkflowActor,
) -> ConsolidatedReportRead:
    if "ADMIN" not in actor.roles:
        raise HTTPException(403, "Only an Administrator can review this report")
    report = await db.scalar(
        select(ConsolidatedReport)
        .where(ConsolidatedReport.id == report_id)
        .with_for_update()
    )
    if report is None:
        raise HTTPException(404, "Report not found")
    reason = comment.strip() if comment else None
    if action == "RETURN" and (not reason or len(reason) < 3):
        raise HTTPException(422, "A return reason of at least 3 characters is required")
    try:
        report.status = decide_consolidated_status(report.status, "ADMIN", action)
    except ValueError as error:
        raise HTTPException(409, str(error)) from None
    report.review_comment = reason
    report.reviewed_by_user_id = actor.user_id
    report.reviewed_at = datetime.now(THIMPHU)
    name = await _dzongkhag_name(db, report.dzongkhag_id)
    stats, sources = await _stored_bundle(db, report.id)
    async with mutation(db):
        await emit(
            db,
            actor,
            "consolidated_report",
            report.id,
            action.lower(),
            recipient=report.submitted_by_user_id,
            data={"status": report.status},
            recorder=capture,
        )
    return _read(report, name, stats, sources)


async def delete_consolidated_report(
    db: AsyncSession, report_id: uuid.UUID, actor: WorkflowActor
) -> None:
    _require_dzongkhag(actor)
    report = await db.scalar(
        select(ConsolidatedReport)
        .where(ConsolidatedReport.id == report_id)
        .with_for_update()
    )
    if report is None:
        raise HTTPException(404, "Report not found")
    if (
        not await _assigned(db, actor.user_id, report.dzongkhag_id)
        or report.submitted_by_user_id != actor.user_id
    ):
        raise HTTPException(404, "Report not found")
    if report.status not in {"DRAFT", "RETURNED"}:
        raise HTTPException(409, "Only a draft or returned report can be deleted")
    async with mutation(db):
        await emit(
            db, actor, "consolidated_report", report.id, "delete", recorder=capture
        )
        await db.delete(report)
