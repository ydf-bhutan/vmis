import uuid
from datetime import UTC, datetime
from typing import Literal

from fastapi import HTTPException
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.services.capture import capture
from app.modules.events.models import Event, EventReport, EventReportAction
from app.modules.notifications.schemas.notification import (
    NotificationSend,
    subject_line,
)
from app.modules.notifications.services.notifications import NotificationService
from app.modules.notifications.services.reviews import mark_review_handled
from app.modules.onboarding.services.common import WorkflowActor, emit, mutation
from app.modules.reports.repositories.queries import ReportScope

ReportAction = Literal["FORWARD", "RETURN", "APPROVE", "RESUBMIT"]


async def _in_scope(db: AsyncSession, report_id: uuid.UUID, scope: ReportScope) -> bool:
    if scope.role == "ADMIN":
        return True
    if scope.role == "CLUSTER_COORDINATOR":
        statement = text(
            """
            SELECT EXISTS (
              SELECT 1 FROM event_reports rep
              JOIN events e ON e.id=rep.event_id
              JOIN event_organizations eo ON eo.event_id=e.id
              JOIN organization_coordinator_assignments a
                ON a.organization_id=eo.organization_id
              WHERE rep.id=:report_id AND rep.submitted_by_user_id=:user_id
                AND a.user_id=:user_id AND a.is_active
            )
            """
        )
    else:
        statement = text(
            """
            SELECT EXISTS (
              SELECT 1 FROM event_reports rep
              JOIN events e ON e.id=rep.event_id
              JOIN event_reporting_dzongkhags ed ON ed.event_id=e.id
              JOIN administrative_area_coordinator_assignments a
                ON a.administrative_area_id=ed.dzongkhag_id
              WHERE rep.id=:report_id AND a.user_id=:user_id AND a.is_active
            )
            """
        )
    return bool(
        await db.scalar(statement, {"report_id": report_id, "user_id": scope.user_id})
    )


async def transition_report(
    db: AsyncSession,
    report_id: uuid.UUID,
    action: ReportAction,
    comment: str | None,
    actor: WorkflowActor,
    scope: ReportScope,
    submitted_at: datetime | None = None,
) -> EventReport:
    report = await db.scalar(
        select(EventReport).where(EventReport.id == report_id).with_for_update()
    )
    if report is None or not await _in_scope(db, report_id, scope):
        raise HTTPException(404, "Report not found")
    reason = comment.strip() if comment else None
    if action == "RETURN" and (not reason or len(reason) < 3):
        raise HTTPException(422, "A return reason of at least 3 characters is required")

    previous = report.status
    if action in {"FORWARD", "APPROVE"}:
        raise HTTPException(
            409, "Submitted event reports are complete without approval."
        )
    if action == "RETURN":
        from app.modules.events.repositories.reports import can_review_report

        if not await can_review_report(db, actor.user_id, report.event_id):
            raise HTTPException(
                403, "Only the assigned reviewer can return this report."
            )
        if submitted_at is not None and submitted_at != report.submitted_at:
            raise HTTPException(
                409, "The report has changed. Refresh before returning it."
            )
        expected = "ADMIN_REVIEW" if scope.role == "ADMIN" else "DZONGKHAG_REVIEW"
        if report.status != "SUBMITTED" or report.workflow_stage != expected:
            raise HTTPException(409, "This report is not awaiting your review")
        report.returned_from_stage = expected
        report.status = "RETURNED"
    else:
        if scope.role != "CLUSTER_COORDINATOR" or (
            report.status != "RETURNED" or report.submitted_by_user_id != actor.user_id
        ):
            raise HTTPException(409, "Only the report owner can resubmit it")
        from app.modules.events.services.event_reports import (
            archive_submission,
            notify_report_reviewers,
        )

        await archive_submission(db, report)
        report.status = "SUBMITTED"
        report.workflow_stage = report.returned_from_stage or "DZONGKHAG_REVIEW"
        report.returned_from_stage = None
        reason = None

        report.submitted_at = report.resubmitted_at = datetime.now(UTC)
        title = await db.scalar(select(Event.title).where(Event.id == report.event_id))
        await notify_report_reviewers(db, report, title or "Event", "resubmit")
    report.change_requested_at = None
    if action != "RESUBMIT":
        report.first_review_at = report.first_review_at or datetime.now(UTC)
    report.review_comment = reason
    report.reviewed_by_user_id = actor.user_id
    report.reviewed_at = datetime.now(UTC)
    async with mutation(db):
        if action == "RETURN":
            await mark_review_handled(db, "event_report", report.id)
            title = await db.scalar(
                select(Event.title).where(Event.id == report.event_id)
            )
            await NotificationService(db).send(
                NotificationSend(
                    type="EVENT_REPORT_RETURN",
                    category="EVENT",
                    title="Event report returned for corrections",
                    body=f'Your report for "{title}" needs corrections. Open it to read the reason.',
                    channels=["IN_APP", "EMAIL"],
                    email_subject=subject_line(f"Report needs corrections: {title}"),
                    recipient_ids=[report.submitted_by_user_id],
                    action_path=f"/dashboard/events/{report.event_id}?tab=report",
                    idempotency_key=f"event-report:{report.id}:return:{report.submitted_at.isoformat()}",
                )
            )
        db.add(
            EventReportAction(
                report_id=report.id,
                action=action.lower(),
                actor_user_id=actor.user_id,
                occurred_at=report.reviewed_at,
            )
        )
        await emit(
            db,
            actor,
            "event_report",
            report.id,
            action.lower(),
            occurred_at=report.reviewed_at,
            recipient=report.submitted_by_user_id,
            data={"previous_status": previous, "status": report.status},
            recorder=capture,
        )
    return report
