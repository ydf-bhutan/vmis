import re
import uuid
from datetime import datetime

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.announcements.services.sanitizer import sanitize_html
from app.modules.events.models import EventReport, EventReportAction
from app.modules.events.repositories import access as access_repo
from app.modules.events.repositories import registrations as registrations_repo
from app.modules.events.repositories import reports as reports_repo
from app.modules.events.repositories.events import get_event
from app.modules.events.repositories.reports import event_report_participant_counts
from app.modules.events.schemas import (
    EventReportListRead,
    EventReportRead,
    EventReportSummary,
)
from app.modules.events.services.event_access import (
    event_visibility_context,
    require_event_visible,
)
from app.modules.events.services.report_export import build_event_report_docx
from app.modules.users.models import User, UserProfile
from app.shared import PaginationMeta, PaginationParams


def revision_action(report: EventReport) -> str | None:
    return "WITHDRAW" if report.status == "SUBMITTED" else None


def event_report_read(report: EventReport) -> EventReportRead:
    return EventReportRead.model_validate(
        {
            "id": report.id,
            "event_id": report.event_id,
            "submitted_by_user_id": report.submitted_by_user_id,
            "event_summary": sanitize_html(report.event_summary),
            "results_challenges": sanitize_html(report.results_challenges),
            "activity_partners": sanitize_html(report.activity_partners),
            "activity_key_outcomes": sanitize_html(report.activity_key_outcomes),
            "initiative_name": sanitize_html(report.initiative_name),
            "initiative_objective": sanitize_html(report.initiative_objective),
            "initiative_outcome": sanitize_html(report.initiative_outcome),
            "initiative_value_addition": sanitize_html(
                report.initiative_value_addition
            ),
            "initiative_status": report.initiative_status,
            "initiative_ydf_alignment": sanitize_html(report.initiative_ydf_alignment),
            "challenges_risks": sanitize_html(report.challenges_risks),
            "opportunities": sanitize_html(report.opportunities),
            "upcoming_plans": sanitize_html(report.upcoming_plans),
            "testimonials": sanitize_html(report.testimonials),
            "media_links": sanitize_html(report.media_links),
            "funds_raised": report.funds_raised,
            "funds_received": report.funds_received,
            "expenditure": report.expenditure,
            "balance": report.funds_raised + report.funds_received - report.expenditure,
            "submitted_at": report.submitted_at,
            "last_edited_at": report.last_edited_at,
            "resubmitted_at": report.resubmitted_at,
            "revision_action": revision_action(report),
            "is_revision": bool(report.returned_from_stage or report.resubmitted_at),
            "status": report.status,
            "workflow_stage": report.workflow_stage,
            "review_comment": report.review_comment,
            "attachments": [
                {
                    "id": link.file.id,
                    "original_filename": link.file.original_filename,
                    "mime_type": link.file.detected_mime_type or link.file.mime_type,
                    "size_bytes": link.file.size_bytes,
                }
                for link in report.attachments
                if link.file.deleted_at is None
            ],
        }
    )


def _report_changes(previous: dict, updated: dict) -> list[dict[str, str]]:
    # Only expose editable report values. Never include storage or user identifiers.
    fields = (
        "event_summary",
        "activity_partners",
        "activity_key_outcomes",
        "initiative_name",
        "initiative_objective",
        "initiative_outcome",
        "initiative_value_addition",
        "initiative_status",
        "initiative_ydf_alignment",
        "results_challenges",
        "challenges_risks",
        "opportunities",
        "funds_raised",
        "funds_received",
        "expenditure",
        "upcoming_plans",
        "testimonials",
        "media_links",
    )
    changes = []
    for field in fields:
        before = str(previous.get(field) or "")
        after = str(updated.get(field) or "")
        if before != after:
            changes.append({"field": field, "previous": before, "updated": after})

    def files(version: dict) -> dict[str, str]:
        return {
            item["id"]: item["original_filename"]
            for item in version.get("attachments", [])
        }

    old_files, new_files = files(previous), files(updated)
    if old_files != new_files:
        changes.append(
            {
                "field": "attachments",
                "previous": "\n".join(sorted(old_files.values())),
                "updated": "\n".join(sorted(new_files.values())),
            }
        )
    return changes


async def report_with_activity(
    db: AsyncSession, report: EventReport, *, include_details: bool
) -> EventReportRead:
    from app.modules.events.schemas.report import EventReportActivity

    result = event_report_read(report)
    rows = (
        await db.execute(
            select(
                EventReportAction.action,
                EventReportAction.occurred_at,
                EventReportAction.actor_user_id,
            )
            .where(EventReportAction.report_id == report.id)
            .order_by(EventReportAction.occurred_at, EventReportAction.id)
        )
    ).all()
    entries = [(row.action, row.occurred_at, row.actor_user_id) for row in rows]
    recorded = {row.action for row in rows}
    # Draft edits are never part of a submitted version.
    versions: list[dict] = []
    if include_details and recorded.intersection({"resubmit", "return"}):
        versions = list(
            await db.scalar(
                select(EventReport.submission_history).where(
                    EventReport.id == report.id
                )
            )
            or []
        )
        if report.status != "DRAFT":
            versions.append(result.model_dump(mode="json"))

    if "submit" not in recorded and (
        report.status != "DRAFT" or report.returned_from_stage
    ):
        original = EventReport.submission_history[0]
        first_at, first_by = (
            await db.execute(
                select(
                    original["submitted_at"].astext,
                    original["submitted_by_user_id"].astext,
                ).where(EventReport.id == report.id)
            )
        ).one()
        if first_at and first_by:
            entries.append(
                ("submit", datetime.fromisoformat(first_at), uuid.UUID(first_by))
            )
        elif (
            not report.resubmitted_at
            and report.status != "DRAFT"
            and "resubmit" not in recorded
        ):
            entries.append(("submit", report.submitted_at, report.submitted_by_user_id))
    actor_ids = {actor for _, _, actor in entries if actor}
    if not entries:
        return result
    actors = {
        row.id: row
        for row in await db.execute(
            select(
                User.id,
                User.email,
                func.coalesce(
                    func.nullif(func.trim(UserProfile.full_name), ""),
                    func.nullif(
                        func.trim(
                            func.concat_ws(
                                " ", UserProfile.first_name, UserProfile.last_name
                            )
                        ),
                        "",
                    ),
                ).label("display_name"),
            )
            .outerjoin(UserProfile, UserProfile.user_id == User.id)
            .where(User.id.in_(actor_ids), User.deleted_at.is_(None))
        )
    }
    # Each submission has one snapshot. A return belongs to the preceding submission.
    # Avoid attributing details to the wrong revision if legacy history is incomplete.
    if len(versions) != sum(
        action in {"submit", "resubmit"} for action, _, _ in entries
    ):
        versions = []
    index = -1
    for action, at, actor in sorted(entries, key=lambda item: item[1]):
        if action in {"submit", "resubmit"}:
            index += 1
        reason = None
        changes = None
        if versions and index >= 0:
            if action == "return":
                reason = versions[index].get("review_comment")
            elif action == "resubmit" and index > 0:
                changes = _report_changes(versions[index - 1], versions[index])
        result.activity.append(
            EventReportActivity.model_validate(
                {
                    "action": action,
                    "occurred_at": at,
                    "actor_name": actors[actor].display_name
                    if actor in actors
                    else None,
                    "actor_email": actors[actor].email if actor in actors else None,
                    "reason": reason,
                    "changes": changes,
                }
            )
        )
    return result


async def read_event_report(
    db: AsyncSession, event_id: uuid.UUID, actor_id: uuid.UUID
) -> EventReportRead | None:
    event = await get_event(db, event_id)
    if event is None:
        raise HTTPException(404, "Event not found")
    is_admin, can_review = await event_visibility_context(db, actor_id)
    reviewer = await reports_repo.can_review_report(db, actor_id, event_id)
    if not reviewer:
        await require_event_visible(
            db,
            event,
            actor_id,
            is_admin=is_admin,
            can_review=can_review,
            read_only=True,
        )
    report = await reports_repo.get_event_report(db, event_id)
    if not report:
        return None
    include_details = (
        reviewer
        or is_admin
        or actor_id in {report.submitted_by_user_id, event.created_by_user_id}
        or bool(await access_repo.co_managed_event_ids(db, actor_id, [event.id]))
    )
    result = await report_with_activity(db, report, include_details=include_details)
    result.can_return = reviewer and report.status == "SUBMITTED"
    return result


async def event_report_summary(
    db: AsyncSession, actor_id: uuid.UUID, search: str | None, scope: str
) -> EventReportSummary:
    from app.modules.permissions.repositories import get_user_permission_codes

    permissions = await get_user_permission_codes(db, actor_id)
    return EventReportSummary.model_validate(
        await reports_repo.event_report_summary(
            db, actor_id, set(permissions), search, scope
        )
    )


async def list_event_reports(
    db: AsyncSession,
    pagination: PaginationParams,
    actor_id: uuid.UUID,
    search: str | None = None,
    event_status: str | None = None,
    report_status: str | None = None,
    scope: str = "all",
) -> tuple[list[EventReportListRead], PaginationMeta]:
    from app.modules.permissions.repositories import get_user_permission_codes

    permissions = await get_user_permission_codes(db, actor_id)
    reports, meta = await reports_repo.list_event_reports(
        db,
        pagination,
        actor_id=actor_id,
        permissions=set(permissions),
        search=search,
        report_status=report_status,
        event_status=event_status,
        scope=scope,
    )
    submitter_ids = {
        row["submitted_by_user_id"]
        for row in reports
        if row["report_status"] not in {"DRAFT", "NOT_SUBMITTED"}
    }
    submitters: dict[uuid.UUID, str] = {}
    if submitter_ids:
        result = await db.execute(
            select(User.id, User.email, UserProfile.full_name)
            .outerjoin(UserProfile, UserProfile.user_id == User.id)
            .where(User.id.in_(submitter_ids))
        )
        submitters = {row.id: row.full_name or row.email for row in result}
    items = []
    for row in reports:
        values = dict(row)
        managed = values.pop("managed")
        reviewer = values.pop("reviewer")
        status = values["report_status"]
        submitted = status not in {"DRAFT", "NOT_SUBMITTED"}
        can_open = bool(
            managed or (submitted and ("events.manage_all" in permissions or reviewer))
        )
        if not submitted:
            values.update(
                submitted_at=None, submitted_by_user_id=None, review_comment=None
            )
        if not can_open:
            values.update(
                report_id=None, review_comment=None, submitted_by_user_id=None
            )
        items.append(
            EventReportListRead(
                **values,
                can_open=can_open,
                can_return=bool(reviewer and status == "SUBMITTED"),
                submitted_by_name=submitters.get(values["submitted_by_user_id"]),
            )
        )
    return items, meta


async def export_event_report(
    db: AsyncSession, event_id: uuid.UUID, actor_id: uuid.UUID
) -> tuple[str, bytes]:
    event = await get_event(db, event_id)
    if event is None:
        raise HTTPException(404, "Event not found")
    is_admin, can_review = await event_visibility_context(db, actor_id)
    reviewer = await reports_repo.can_review_report(db, actor_id, event_id)
    if not reviewer:
        await require_event_visible(
            db,
            event,
            actor_id,
            is_admin=is_admin,
            can_review=can_review,
            read_only=True,
        )
    report = await reports_repo.get_event_report(db, event_id)
    if report is None:
        raise HTTPException(404, "Event report not found")

    registered_total, *_ = await registrations_repo.participant_summary_counts(
        db, event_id
    )
    confirmed_present, gender_counts = await event_report_participant_counts(
        db, event_id
    )
    prepared_by = await db.scalar(
        select(UserProfile.full_name).where(
            UserProfile.user_id == report.submitted_by_user_id
        )
    )
    if not prepared_by:
        prepared_by = await db.scalar(
            select(User.email).where(User.id == report.submitted_by_user_id)
        )
    filename = re.sub(r"[^A-Za-z0-9._-]+", "-", event.title).strip("-._")
    filename = f"{filename or 'event'}-report.docx"
    return filename, build_event_report_docx(
        event,
        report,
        prepared_by=prepared_by or "Not recorded",
        registered_total=registered_total,
        participant_genders=gender_counts,
        confirmed_present=confirmed_present,
    )
