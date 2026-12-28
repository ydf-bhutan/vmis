import uuid
from datetime import UTC, datetime
from typing import Literal

from fastapi import HTTPException
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.capture import capture
from app.modules.events.models import EventReport
from app.modules.onboarding.services.common import WorkflowActor, emit, mutation
from app.modules.reports.repositories import ReportScope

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
    if action == "FORWARD":
        if scope.role != "DZONGKHAG_COORDINATOR" or (
            report.status != "SUBMITTED" or report.workflow_stage != "DZONGKHAG_REVIEW"
        ):
            raise HTTPException(409, "This report is not awaiting Dzongkhag review")
        report.workflow_stage = "ADMIN_REVIEW"
    elif action == "APPROVE":
        if scope.role != "ADMIN" or (
            report.status != "SUBMITTED" or report.workflow_stage != "ADMIN_REVIEW"
        ):
            raise HTTPException(409, "This report is not awaiting Administrator review")
        report.status = "APPROVED"
        report.workflow_stage = "COMPLETE"
    elif action == "RETURN":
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
        report.status = "SUBMITTED"
        report.workflow_stage = report.returned_from_stage or "DZONGKHAG_REVIEW"
        report.returned_from_stage = None
        reason = None

    report.review_comment = reason
    report.reviewed_by_user_id = actor.user_id
    report.reviewed_at = datetime.now(UTC)
    async with mutation(db):
        await emit(
            db,
            actor,
            "event_report",
            report.id,
            action.lower(),
            recipient=report.submitted_by_user_id,
            data={"previous_status": previous, "status": report.status},
            recorder=capture,
        )
    return report
