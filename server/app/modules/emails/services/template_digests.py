from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.modules.emails.models import EmailJob
from app.modules.emails.schemas.context import (
    DecisionDigestContext,
    ReviewDigestContext,
)
from app.modules.emails.services.dispatch import review_reference
from app.modules.emails.services.reviewers import reviewers
from app.modules.emails.services.template_accounts import SuppressedEmail
from app.modules.emails.templates import (
    EmailTemplate,
    decision_digest_email,
    review_digest_email,
    workflow_email,
)
from app.modules.notifications.models import NotificationPreference
from app.modules.onboarding.models import WorkflowEvent


async def decision_digest(
    db: AsyncSession, job: EmailJob, settings: Settings
) -> EmailTemplate:
    """List the latest decision on each of this person's submissions."""
    if await db.scalar(
        select(NotificationPreference.id).where(
            NotificationPreference.user_id == job.recipient_user_id,
            NotificationPreference.category == "WORKFLOW",
            NotificationPreference.email.is_(False),
        )
    ):
        raise SuppressedEmail("PREFERENCE_DISABLED")
    latest: dict[tuple[str, str], EmailTemplate] = {}
    for event_id in DecisionDigestContext.model_validate(job.context).event_ids:
        event = await db.get(WorkflowEvent, event_id)
        if event is None or event.recipient_user_id != job.recipient_user_id:
            continue
        domain, _, action = event.topic.partition(".")
        reference = str(event.payload["entity_id"])
        # A second decision on the same submission replaces the first.
        latest.pop((domain, reference), None)
        latest[domain, reference] = workflow_email(
            domain,
            action,
            reference,
            settings.frontend_url,
            psea_required=event.payload.get("psea_required") is True,
        )
    if not latest:
        raise SuppressedEmail("NOTIFICATION_OWNER_CHANGED")
    decisions = list(latest.values())
    if len(decisions) == 1:
        return decisions[0]
    return decision_digest_email(decisions, settings.frontend_url)


async def review_digest(
    db: AsyncSession, job: EmailJob, settings: Settings, *, reminder: bool = False
) -> EmailTemplate:
    """List only items that still need this reviewer's decision."""
    preference = await db.scalar(
        select(NotificationPreference).where(
            NotificationPreference.user_id == job.recipient_user_id,
            NotificationPreference.category == "WORKFLOW",
        )
    )
    if preference and not preference.email:
        raise SuppressedEmail("PREFERENCE_DISABLED")
    items: list[tuple[str, str, bool]] = []
    for event_id in ReviewDigestContext.model_validate(job.context).event_ids:
        event = await db.get(WorkflowEvent, event_id)
        if event is None:
            continue
        item = (
            event.topic.partition(".")[0],
            review_reference(event),
            event.payload.get("psea_version") is not None,
        )
        # A resubmission inside the waiting period refers to the same item.
        if item not in items and await reviewers(
            db, event, settings, recipient_id=job.recipient_user_id
        ):
            items.append(item)
    if not items:
        raise SuppressedEmail("REVIEW_NO_LONGER_AUTHORIZED")
    if len(items) == 1 and not reminder:
        domain, reference, psea = items[0]
        return workflow_email(
            domain,
            "REVIEW_REQUIRED",
            reference,
            settings.frontend_url,
            psea_review=psea,
        )
    return review_digest_email(items, settings.frontend_url, reminder=reminder)
