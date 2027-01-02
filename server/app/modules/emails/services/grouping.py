"""Collect related notices into one delayed email per person."""

import uuid
from datetime import timedelta
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.emails.models import EmailJob
from app.modules.emails.schemas.job import EmailEnqueue, TemplateName
from app.modules.emails.services.queue import EmailService
from app.modules.notifications.models import (
    NotificationPreference,
    NotificationReceipt,
)
from app.modules.onboarding.models import WorkflowEvent
from app.modules.onboarding.services.common import now
from app.modules.users.models import User, UserStatus

# Every item is checked again before sending, so bound the work per email.
MAX_ITEMS = 50


async def _queue_grouped(
    db: AsyncSession,
    users: list[User],
    item_id: uuid.UUID,
    delay_seconds: int,
    *,
    template: TemplateName,
    field: str,
    key: str,
    group: dict[str, Any] | None = None,
) -> list[EmailJob]:
    """Add the item to each person's waiting email, or start a new one.

    A waiting job is not yet due, so no publisher or worker can hold it. Jobs
    deferred by sender quotas also wait, and keep collecting items meanwhile.
    """
    if not users:
        return []
    group = group or {}
    current = now()
    waiting: dict[uuid.UUID | None, EmailJob] = {}
    for job in await db.scalars(
        select(EmailJob)
        .where(
            EmailJob.recipient_user_id.in_([user.id for user in users]),
            EmailJob.template_name == template,
            EmailJob.context.contains(group),
            EmailJob.status == "PENDING",
            EmailJob.attempts == 0,
            EmailJob.available_at > current,
        )
        .order_by(EmailJob.created_at, EmailJob.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ):
        waiting[job.recipient_user_id] = job
    fresh, jobs = [], []
    for user in users:
        existing = waiting.get(user.id)
        items = existing.context[field] if existing else []
        if (
            existing is None
            or existing.recipient_email != user.email
            or len(items) >= MAX_ITEMS
        ):
            fresh.append(user)
            continue
        if str(item_id) not in items:
            existing.context = {**existing.context, field: [*items, str(item_id)]}
        jobs.append(existing)
    added = await EmailService(db).enqueue_many(
        [
            EmailEnqueue(
                recipient_email=user.email,
                recipient_user_id=user.id,
                template_name=template,
                context={**group, field: [item_id]},
                idempotency_key=f"{key}:{item_id}:user:{user.id}",
            )
            for user in fresh
        ]
    )
    for job in added:
        job.available_at = current + timedelta(seconds=delay_seconds)
    await db.flush()
    return [*jobs, *added]


async def queue_review_emails(
    db: AsyncSession, event: WorkflowEvent, reviewers: list[User], delay_seconds: int
) -> None:
    """One email for everything submitted to a reviewer within the delay."""
    await _queue_grouped(
        db,
        reviewers,
        event.id,
        delay_seconds,
        template="REVIEW_DIGEST",
        field="event_ids",
        key="review-digest",
    )


async def queue_review_reminder_emails(
    db: AsyncSession, event: WorkflowEvent, reviewers: list[User], delay_seconds: int
) -> None:
    """One email for everything that has waited too long for a reviewer."""
    await _queue_grouped(
        db,
        reviewers,
        event.id,
        delay_seconds,
        template="REVIEW_REMINDER",
        field="event_ids",
        key="review-reminder",
    )


async def queue_decision_emails(
    db: AsyncSession, event: WorkflowEvent, owners: list[User], delay_seconds: int
) -> None:
    """One email for every decision an applicant receives within the delay."""
    await _queue_grouped(
        db,
        owners,
        event.id,
        delay_seconds,
        template="DECISION_DIGEST",
        field="event_ids",
        key="decision-digest",
    )


async def queue_event_update_emails(
    db: AsyncSession,
    event_id: uuid.UUID,
    message_id: uuid.UUID,
    volunteer_ids: list[uuid.UUID],
    delay_seconds: int,
) -> None:
    """One email for repeated edits to the same event within the delay."""
    volunteers = list(
        await db.scalars(
            select(User)
            .outerjoin(
                NotificationPreference,
                (NotificationPreference.user_id == User.id)
                & (NotificationPreference.category == "EVENT"),
            )
            .where(
                User.id.in_(volunteer_ids),
                User.status == UserStatus.ACTIVE,
                User.deleted_at.is_(None),
                NotificationPreference.id.is_(None)
                | NotificationPreference.email.is_(True),
            )
        )
    )
    jobs = await _queue_grouped(
        db,
        volunteers,
        message_id,
        delay_seconds,
        template="EVENT_UPDATE",
        field="message_ids",
        key="event-update",
        group={"event_id": str(event_id)},
    )
    await attach_email_jobs(db, [message_id], jobs)


async def attach_email_jobs(
    db: AsyncSession, message_ids: list[uuid.UUID], jobs: list[EmailJob]
) -> None:
    """Link receipts to their shared email; retention keeps both while it waits."""
    if not jobs:
        return
    await db.execute(
        update(NotificationReceipt)
        .where(
            NotificationReceipt.message_id.in_(message_ids),
            NotificationReceipt.user_id == EmailJob.recipient_user_id,
            NotificationReceipt.email_job_id.is_(None),
            EmailJob.id.in_([job.id for job in jobs]),
        )
        .values(email_job_id=EmailJob.id)
        .execution_options(synchronize_session=False)
    )
