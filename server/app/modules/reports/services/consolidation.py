import uuid
from datetime import date, datetime

from fastapi import HTTPException
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.services.capture import capture
from app.modules.onboarding.services.common import WorkflowActor, emit, mutation
from app.modules.reports.models import ConsolidatedReport, ConsolidatedReportSource
from app.modules.reports.schemas.report import (
    ConsolidatedPreview,
    ConsolidatedReportInput,
    ConsolidatedReportRead,
)
from app.modules.reports.services.consolidation_sources import (
    NARRATIVE,
    THIMPHU,
    assigned,
    bundle,
    dzongkhag_name,
    read,
    require_dzongkhag,
    stored_bundle,
    today_in_thimphu,
)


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


async def preview_consolidated_report(
    db: AsyncSession,
    *,
    actor: WorkflowActor,
    dzongkhag_id: uuid.UUID,
    date_from: date,
    date_to: date,
) -> ConsolidatedPreview:
    require_dzongkhag(actor)
    if date_from > date_to:
        raise HTTPException(422, "date_from must not be after date_to")
    if not await assigned(db, actor.user_id, dzongkhag_id):
        raise HTTPException(403, "This Dzongkhag is outside your assignment")
    name = await dzongkhag_name(db, dzongkhag_id)
    existing = await db.scalar(
        select(ConsolidatedReport).where(
            ConsolidatedReport.dzongkhag_id == dzongkhag_id,
            ConsolidatedReport.date_from == date_from,
            ConsolidatedReport.date_to == date_to,
        )
    )
    if existing and existing.status not in {"DRAFT", "RETURNED"}:
        stats, sources = await stored_bundle(db, existing.id)
    else:
        stats, sources, _ids = await bundle(db, dzongkhag_id, date_from, date_to)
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
    require_dzongkhag(actor)
    if data.date_from > data.date_to:
        raise HTTPException(422, "date_from must not be after date_to")
    if not data.title.strip():
        raise HTTPException(422, "Enter a report title")
    if not await assigned(db, actor.user_id, data.dzongkhag_id):
        raise HTTPException(403, "This Dzongkhag is outside your assignment")
    stats, sources, source_ids = await bundle(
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
    name = await dzongkhag_name(db, data.dzongkhag_id)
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
            if report.submitted_by_user_id != actor.user_id or not await assigned(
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
    return read(report, name, stats, sources)


async def read_consolidated_report(
    db: AsyncSession, report_id: uuid.UUID, actor: WorkflowActor
) -> ConsolidatedReportRead:
    report = await db.get(ConsolidatedReport, report_id)
    if report is None:
        raise HTTPException(404, "Report not found")
    admin = "ADMIN" in actor.roles
    if not admin and not await assigned(db, actor.user_id, report.dzongkhag_id):
        raise HTTPException(404, "Report not found")
    if admin and report.status == "DRAFT":
        raise HTTPException(404, "Report not found")
    name = await dzongkhag_name(db, report.dzongkhag_id)
    stats, sources = await stored_bundle(db, report.id)
    return read(report, name, stats, sources)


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
    name = await dzongkhag_name(db, report.dzongkhag_id)
    stats, sources = await stored_bundle(db, report.id)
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
    return read(report, name, stats, sources)


async def delete_consolidated_report(
    db: AsyncSession, report_id: uuid.UUID, actor: WorkflowActor
) -> None:
    require_dzongkhag(actor)
    report = await db.scalar(
        select(ConsolidatedReport)
        .where(ConsolidatedReport.id == report_id)
        .with_for_update()
    )
    if report is None:
        raise HTTPException(404, "Report not found")
    if (
        not await assigned(db, actor.user_id, report.dzongkhag_id)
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
