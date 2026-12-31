"""Remind reviewers once about submissions that have waited about three days."""

import uuid
from collections import defaultdict
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.modules.emails.services.dispatch import review_reference
from app.modules.emails.services.grouping import queue_review_reminder_emails
from app.modules.emails.services.reviewers import ENTITIES, reviewers
from app.modules.emails.templates.digests import review_groups, waiting_title
from app.modules.events.models import EventReport
from app.modules.events.services.report_reviewers import report_reviewers
from app.modules.notifications.models import NotificationPreference
from app.modules.notifications.schemas.notification import NotificationSend
from app.modules.notifications.services.notifications import NotificationService
from app.modules.onboarding.models import WorkflowEvent
from app.modules.onboarding.services.common import now
from app.modules.reports.models import ProgrammeReport
from app.modules.reports.services.programme_recipients import forwarders
from app.modules.users.models import User

REMIND_AFTER = timedelta(days=3)
# Older requests are left alone, which also bounds each search.
IGNORE_AFTER = timedelta(days=30)
REMINDER_HOUR = 9
REQUESTS_PER_RUN = 200
BHUTAN = ZoneInfo("Asia/Thimphu")


def _cutoff(current: datetime) -> datetime:
    """Three days before the latest 9 AM in Bhutan.

    The cutoff moves once a day, so each reviewer's items become due together.
    """
    local = current.astimezone(BHUTAN)
    due = local.replace(hour=REMINDER_HOUR, minute=0, second=0, microsecond=0)
    if due > local:
        due -= timedelta(days=1)
    return due - REMIND_AFTER


async def _has_no_reviewer(db: AsyncSession, event: WorkflowEvent) -> bool:
    """A report waiting for a coordinator to be assigned; admins cannot review it."""
    if event.topic.startswith("programme_report."):
        programme = await db.get(ProgrammeReport, uuid.UUID(event.payload["entity_id"]))
        if programme is None or programme.status != "WITH_DZONGKHAG":
            return False
        return (await forwarders(db, programme))[1]
    if not event.topic.startswith("event_report."):
        return False
    report = await db.get(EventReport, uuid.UUID(event.payload["entity_id"]))
    if report is None or report.status != "SUBMITTED":
        return False
    _, unassigned = await report_reviewers(db, report)
    return unassigned


async def send_review_reminders(
    db: AsyncSession, *, current_time: datetime | None = None
) -> int:
    """Queue reminders and return how many reviewers received one."""
    cutoff = _cutoff(current_time or now())
    topics = [f"{domain}.REVIEW_REQUIRED" for domain in ENTITIES]
    due = select(WorkflowEvent).where(
        WorkflowEvent.topic.in_(topics),
        WorkflowEvent.processed_at.is_not(None),
        WorkflowEvent.created_at <= cutoff,
        WorkflowEvent.created_at > cutoff - IGNORE_AFTER,
        ~WorkflowEvent.payload.has_key("reminded"),
    )
    if not await db.scalar(select(due.exists())):
        return 0
    # Overlapping runs would otherwise remind the same reviewers twice.
    await db.execute(select(func.pg_advisory_xact_lock(90721025)))
    events = list(
        await db.scalars(
            due.order_by(WorkflowEvent.created_at, WorkflowEvent.id)
            .limit(REQUESTS_PER_RUN)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
    )
    entity_id = WorkflowEvent.payload["entity_id"].astext
    latest = {
        (topic, entity): created_at
        for topic, entity, created_at in await db.execute(
            select(WorkflowEvent.topic, entity_id, func.max(WorkflowEvent.created_at))
            .where(
                WorkflowEvent.topic.in_(topics),
                entity_id.in_([str(e.payload.get("entity_id")) for e in events]),
            )
            .group_by(WorkflowEvent.topic, entity_id)
        )
    }
    settings = get_settings()
    waiting: dict[uuid.UUID, list[tuple[str, str, bool]]] = defaultdict(list)
    first_event: dict[uuid.UUID, uuid.UUID] = {}
    for event in events:
        try:
            if await _has_no_reviewer(db, event):
                continue  # Remind the coordinator once one is assigned.
            # A resubmission starts its own three days.
            superseded = (
                latest[event.topic, str(event.payload["entity_id"])] > event.created_at
            )
            people = [] if superseded else await reviewers(db, event, settings)
        except (ValueError, KeyError, TypeError):
            people = []  # Dispatch has already reported a malformed event.
        event.payload = {**event.payload, "reminded": True}
        if not people:
            continue
        for person in people:
            waiting[person.id].append(
                (
                    event.topic.partition(".")[0],
                    review_reference(event),
                    event.payload.get("psea_version") is not None,
                )
            )
            first_event.setdefault(person.id, event.id)
        await queue_review_reminder_emails(
            db,
            event,
            await _wanting_email(db, people),
            settings.review_email_delay_seconds,
        )
    for reviewer_id, items in waiting.items():
        groups = review_groups(items)
        await NotificationService(db).send(
            NotificationSend(
                type="REVIEW_REMINDER",
                category="WORKFLOW",
                title=waiting_title(len(items)),
                body="Submitted three or more days ago: "
                + ", ".join(text for text, _ in groups)
                + ".",
                action_path=groups[0][1] if len(groups) == 1 else None,
                channels=["IN_APP"],
                recipient_ids=[reviewer_id],
                idempotency_key=f"review-reminder:{first_event[reviewer_id]}:{reviewer_id}",
            )
        )
    await db.commit()
    return len(waiting)


async def _wanting_email(db: AsyncSession, people: list[User]) -> list[User]:
    declined = set(
        await db.scalars(
            select(NotificationPreference.user_id).where(
                NotificationPreference.user_id.in_([person.id for person in people]),
                NotificationPreference.category == "WORKFLOW",
                NotificationPreference.email.is_(False),
            )
        )
    )
    return [person for person in people if person.id not in declined]
