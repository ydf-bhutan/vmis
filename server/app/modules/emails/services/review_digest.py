"""Collect review requests into one delayed email per reviewer."""

import uuid
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.emails.models import EmailJob
from app.modules.emails.schemas import EmailEnqueue, ReviewDigestContext
from app.modules.emails.services.queue import EmailService
from app.modules.onboarding.models import WorkflowEvent
from app.modules.onboarding.services.common import now
from app.modules.users.models import User

TEMPLATE = "REVIEW_DIGEST"
# Every item is authorized again before sending, so bound the work per email.
MAX_ITEMS = 50


async def queue_review_emails(
    db: AsyncSession, event: WorkflowEvent, reviewers: list[User], delay_seconds: int
) -> None:
    """Add the event to each reviewer's waiting email, or start a new one.

    A waiting job is not yet due, so no publisher or worker can hold it. Jobs
    deferred by sender quotas also wait, and keep collecting items meanwhile.
    """
    if not reviewers:
        return
    current = now()
    waiting: dict[uuid.UUID | None, EmailJob] = {}
    for job in await db.scalars(
        select(EmailJob)
        .where(
            EmailJob.recipient_user_id.in_([user.id for user in reviewers]),
            EmailJob.template_name == TEMPLATE,
            EmailJob.status == "PENDING",
            EmailJob.attempts == 0,
            EmailJob.available_at > current,
        )
        .order_by(EmailJob.created_at, EmailJob.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ):
        waiting[job.recipient_user_id] = job
    fresh = []
    for user in reviewers:
        existing = waiting.get(user.id)
        items = existing.context["event_ids"] if existing else []
        if (
            existing is None
            or existing.recipient_email != user.email
            or len(items) >= MAX_ITEMS
        ):
            fresh.append(user)
        elif str(event.id) not in items:
            existing.context = {"event_ids": [*items, str(event.id)]}
    jobs = await EmailService(db).enqueue_many(
        [
            EmailEnqueue(
                recipient_email=user.email,
                recipient_user_id=user.id,
                template_name="REVIEW_DIGEST",
                context=ReviewDigestContext(event_ids=[event.id]).model_dump(),
                idempotency_key=f"review-digest:{event.id}:user:{user.id}",
            )
            for user in fresh
        ]
    )
    for job in jobs:
        job.available_at = current + timedelta(seconds=delay_seconds)
    await db.flush()
