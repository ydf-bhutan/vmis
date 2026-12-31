import uuid
from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy import exists, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.services.capture import capture
from app.modules.coordinators.services.scope import area_scope, organization_scope
from app.modules.events.models import (
    Event,
    EventDzongkhag,
    EventOrganization,
    EventReport,
    EventReportAction,
    EventReportFile,
)
from app.modules.events.repositories import access as access_repo
from app.modules.events.repositories import reports as reports_repo
from app.modules.events.repositories.events import get_event
from app.modules.events.schemas import EventReportInput, EventReportRead
from app.modules.events.schemas.report import EventReportRevisionInput
from app.modules.events.services.event_edit_notices import notify_recipients
from app.modules.events.services.event_report_views import (
    event_report_read,
    report_with_activity,
    revision_action,
)
from app.modules.events.services.report_reviewers import report_reviewers
from app.modules.files.constants import GENERAL_PRIVATE_IMAGE, FileStatus
from app.modules.files.models.file import File
from app.modules.files.services.common import capture_file
from app.modules.notifications.schemas.notification import NotificationSend
from app.modules.notifications.services.reviews import mark_review_handled
from app.modules.onboarding.models import WorkflowEvent
from app.modules.onboarding.services.common import WorkflowActor, emit, mutation

MAX_EVENT_REPORT_IMAGE_SIZE = 5 * 1024 * 1024


async def _report_editor(
    db: AsyncSession, event_id: uuid.UUID, actor: WorkflowActor
) -> Event:
    actor_id = actor.user_id
    event = await get_event(db, event_id, lock=True)
    if event is None:
        raise HTTPException(404, "Event not found")
    co_manages = (
        bool(await access_repo.co_managed_event_ids(db, actor_id, [event.id]))
        if event.created_by_user_id != actor_id
        else False
    )
    if event.created_by_user_id != actor_id and not co_manages:
        raise HTTPException(404, "Event not found")
    now = datetime.now(UTC)
    completed = (
        event.published_at is not None
        and event.cancelled_at is None
        and (
            event.completed_at is not None
            or (
                event.end_at is not None
                and event.end_at <= now
                and event.status in {"OPEN", "ARCHIVED"}
            )
        )
    )
    if not completed:
        raise HTTPException(409, "The event report is available after completion")

    if not co_manages:
        await _require_event_report_contributor_scope(
            db, event_id, actor_id, set(actor.roles)
        )
    return event


async def archive_submission(db: AsyncSession, report: EventReport) -> None:
    # Private snapshots never enter the audit log or the regular read response.
    await db.refresh(report, attribute_names=["submission_history"])
    snapshot = event_report_read(report).model_dump(mode="json")
    report.submission_history = [*report.submission_history, snapshot]


async def notify_report_reviewers(
    db: AsyncSession, report: EventReport, title: str, action: str
) -> None:
    recipients, unassigned = await report_reviewers(db, report)
    if not recipients:
        return
    if action != "withdraw":
        db.add(
            WorkflowEvent(
                topic="event_report.REVIEW_REQUIRED",
                payload={
                    "entity_id": str(report.id),
                    "reference": str(report.event_id),
                    "revised": action == "resubmit",
                    "unassigned": unassigned,
                },
            )
        )
        await db.flush()
        return
    assert report.submitted_at is not None
    await mark_review_handled(db, "event_report", report.id)
    await notify_recipients(
        db,
        NotificationSend(
            type="EVENT_REPORT_WITHDRAW",
            category="EVENT",
            title="Event report withdrawn",
            body=f"{title}: The coordinator withdrew the report for editing.",
            channels=["IN_APP"],
            recipient_ids=[recipients[0]],
            action_path=f"/dashboard/events/{report.event_id}?tab=report",
            idempotency_key=f"event-report:{report.id}:withdraw:{report.submitted_at.isoformat()}",
        ),
        recipients,
    )


async def revise_event_report(
    db: AsyncSession,
    event_id: uuid.UUID,
    data: EventReportRevisionInput,
    actor: WorkflowActor,
) -> EventReportRead:
    async with mutation(db):
        event = await _report_editor(db, event_id, actor)
        report = await reports_repo.get_event_report(db, event_id, lock=True)
        if report is None:
            raise HTTPException(404, "Event report not found")
        if (
            data.submitted_at != report.submitted_at
            or revision_action(report) != data.action
        ):
            raise HTTPException(
                409, "The report changed. Refresh and check its review status."
            )
        action = "withdraw"
        await notify_report_reviewers(db, report, event.title, action)
        await archive_submission(db, report)
        report.change_requested_at = None
        report.returned_from_stage = report.workflow_stage
        report.status = "DRAFT"
        report.workflow_stage = "DRAFT"
        await emit(
            db,
            actor,
            "event_report",
            report.id,
            action,
            data={"status": report.status},
            recorder=capture,
        )
    return await report_with_activity(db, report, include_details=True)


async def _load_report_files(
    db: AsyncSession,
    data: EventReportInput,
    actor_id: uuid.UUID,
    current_file_ids: set[uuid.UUID],
) -> list[File]:
    files: list[File] = []
    if data.attachment_file_ids:
        files = list(
            (
                await db.scalars(
                    select(File)
                    .where(
                        File.id.in_(data.attachment_file_ids),
                        or_(
                            File.uploaded_by_user_id == actor_id,
                            File.id.in_(current_file_ids),
                        ),
                        File.status == FileStatus.READY,
                        File.deleted_at.is_(None),
                        File.purpose == GENERAL_PRIVATE_IMAGE,
                    )
                    .with_for_update()
                )
            ).all()
        )
        if len(files) != len(data.attachment_file_ids):
            raise HTTPException(422, "One or more report images are unavailable")
        for file in files:
            mime_type = file.detected_mime_type or file.mime_type
            if (
                mime_type not in {"image/png", "image/jpeg"}
                or file.size_bytes is None
                or file.size_bytes <= 0
                or file.size_bytes > MAX_EVENT_REPORT_IMAGE_SIZE
                or (not file.is_temporary and file.id not in current_file_ids)
            ):
                raise HTTPException(
                    422,
                    "Report evidence must be your verified PNG or JPEG uploads of 5 MB or less",
                )
    return files


async def save_event_report(
    db: AsyncSession,
    event_id: uuid.UUID,
    data: EventReportInput,
    actor: WorkflowActor,
) -> EventReportRead:
    event = await _report_editor(db, event_id, actor)
    actor_id = actor.user_id
    roles = actor.roles
    report = await reports_repo.get_event_report(db, event_id, lock=True)
    if report is not None and report.status in {"SUBMITTED", "APPROVED"}:
        raise HTTPException(
            409,
            "Approved reports are locked."
            if report.status == "APPROVED"
            else "Reopen the submitted report before editing.",
        )
    revision = bool(
        report and (report.status == "RETURNED" or report.returned_from_stage)
    )
    if report and report.status == "RETURNED":
        await archive_submission(db, report)
    now = datetime.now(UTC)
    current_file_ids = (
        {link.file_id for link in report.attachments} if report else set()
    )
    files = await _load_report_files(db, data, actor_id, current_file_ids)

    if report is None:
        report = EventReport(
            event_id=event.id,
            submitted_by_user_id=actor_id,
            event_summary=data.event_summary,
            results_challenges=data.results_challenges,
            activity_partners=data.activity_partners,
            activity_key_outcomes=data.activity_key_outcomes,
            initiative_name=data.initiative_name,
            initiative_objective=data.initiative_objective,
            initiative_outcome=data.initiative_outcome,
            initiative_value_addition=data.initiative_value_addition,
            initiative_status=data.initiative_status,
            initiative_ydf_alignment=data.initiative_ydf_alignment,
            challenges_risks=data.challenges_risks,
            opportunities=data.opportunities,
            upcoming_plans=data.upcoming_plans,
            testimonials=data.testimonials,
            media_links=data.media_links,
            funds_raised=data.funds_raised,
            funds_received=data.funds_received,
            expenditure=data.expenditure,
            submitted_at=now,
            status="DRAFT" if data.workflow_action == "SAVE_DRAFT" else "SUBMITTED",
            workflow_stage=(
                "DRAFT"
                if data.workflow_action == "SAVE_DRAFT"
                else "DZONGKHAG_REVIEW"
                if "CLUSTER_COORDINATOR" in roles and "ADMIN" not in roles
                else "ADMIN_REVIEW"
            ),
            attachments=[],
        )
        db.add(report)
        await db.flush()
    else:
        report.submitted_by_user_id = actor_id
        report.event_summary = data.event_summary
        report.results_challenges = data.results_challenges
        report.activity_partners = data.activity_partners
        report.activity_key_outcomes = data.activity_key_outcomes
        report.initiative_name = data.initiative_name
        report.initiative_objective = data.initiative_objective
        report.initiative_outcome = data.initiative_outcome
        report.initiative_value_addition = data.initiative_value_addition
        report.initiative_status = data.initiative_status
        report.initiative_ydf_alignment = data.initiative_ydf_alignment
        report.challenges_risks = data.challenges_risks
        report.opportunities = data.opportunities
        report.upcoming_plans = data.upcoming_plans
        report.testimonials = data.testimonials
        report.media_links = data.media_links
        report.funds_raised = data.funds_raised
        report.funds_received = data.funds_received
        report.expenditure = data.expenditure
        if data.workflow_action == "SUBMIT" or not revision:
            report.submitted_at = now
        if data.workflow_action == "SAVE_DRAFT":
            report.status = "DRAFT"
            report.workflow_stage = "DRAFT"
        else:
            report.status = "SUBMITTED"
            report.workflow_stage = report.returned_from_stage or (
                "DZONGKHAG_REVIEW"
                if "CLUSTER_COORDINATOR" in roles and "ADMIN" not in roles
                else "ADMIN_REVIEW"
            )
            report.returned_from_stage = None
            report.review_comment = None
            report.reviewed_by_user_id = None
            report.reviewed_at = None
        requested_file_ids = set(data.attachment_file_ids)
        report.attachments[:] = [
            link for link in report.attachments if link.file_id in requested_file_ids
        ]

    for file in files:
        if file.is_temporary:
            await capture_file(db, file, actor_id, "FILE_PROMOTED")
        file.is_temporary = False
        file.expires_at = None
        if file.id not in current_file_ids:
            report.attachments.append(
                EventReportFile(file_id=file.id, uploaded_by_user_id=actor_id)
            )

    report.last_edited_at = now
    action = "save_draft" if report.status == "DRAFT" else "submit"
    async with mutation(db):
        if revision and report.status == "SUBMITTED":
            action = "resubmit"
            report.resubmitted_at = now
        if action != "save_draft":
            await notify_report_reviewers(db, report, event.title, action)
            db.add(
                EventReportAction(
                    report_id=report.id,
                    action=action,
                    actor_user_id=actor_id,
                    occurred_at=now,
                )
            )
        await emit(
            db,
            actor,
            "event_report",
            report.id,
            action,
            occurred_at=now,
            data={"status": report.status},
            audit_changes={"count": len(data.attachment_file_ids)},
            recorder=capture,
        )
    saved = await reports_repo.get_event_report(db, event_id)
    assert saved is not None
    return await report_with_activity(db, saved, include_details=True)


async def delete_event_report_draft(
    db: AsyncSession, event_id: uuid.UUID, actor: WorkflowActor
) -> None:
    event = await get_event(db, event_id, lock=True)
    if event is None:
        raise HTTPException(404, "Event report not found")
    if event.created_by_user_id == actor.user_id:
        await _require_event_report_contributor_scope(
            db, event_id, actor.user_id, set(actor.roles)
        )
    elif not await access_repo.co_managed_event_ids(db, actor.user_id, [event.id]):
        raise HTTPException(404, "Event report not found")
    report = await reports_repo.get_event_report(db, event_id)
    if report is None:
        raise HTTPException(404, "Event report not found")
    if report.submitted_by_user_id != actor.user_id:
        raise HTTPException(404, "Event report not found")
    if report.status != "DRAFT" or report.returned_from_stage:
        raise HTTPException(
            409, "Only a draft that has never been submitted can be deleted"
        )
    async with mutation(db):
        await emit(
            db,
            actor,
            "event_report",
            report.id,
            "delete_draft",
            data={"before": {"status": report.status}, "after": None},
            recorder=capture,
        )
        await db.delete(report)


async def _require_event_report_contributor_scope(
    db: AsyncSession,
    event_id: uuid.UUID,
    actor_id: uuid.UUID,
    roles: set[str],
) -> None:
    if "ADMIN" in roles:
        return
    assigned = await db.scalar(
        select(
            exists().where(
                EventOrganization.event_id == event_id,
                EventOrganization.organization_id.in_(organization_scope(actor_id)),
            )
            | exists().where(
                EventDzongkhag.event_id == event_id,
                EventDzongkhag.dzongkhag_id.in_(area_scope(actor_id)),
            )
        )
    )
    if not assigned:
        raise HTTPException(404, "Event report not found")
