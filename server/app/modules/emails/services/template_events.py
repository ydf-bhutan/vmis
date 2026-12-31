import re
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.modules.emails.models import EmailJob
from app.modules.emails.schemas.context import EventReminderContext, EventUpdateContext
from app.modules.emails.services.template_accounts import SuppressedEmail
from app.modules.emails.templates import (
    EmailTemplate,
    event_facts,
    event_reminders_email,
    notification_email,
    with_notification_copy,
)
from app.modules.events.models import Event, EventRegistration, EventReport
from app.modules.notifications.models import NotificationMessage, NotificationPreference
from app.modules.onboarding.services.common import now

EVENT_PATH = re.compile(
    r"/dashboard/(?:volunteer-)?events/([0-9a-f-]{36})(?:\?tab=report)?"
)


CANCELLED_KEY = re.compile(r"event-cancelled:([0-9a-f-]{36})")


# These notices only make sense while the volunteer still holds this place.
PLACE_NOTICES = {
    "EVENT_DETAILS_UPDATED": "REGISTERED",
    "EVENT_WAITLIST_PROMOTED": "REGISTERED",
}


async def _require_place(
    db: AsyncSession, event_id: uuid.UUID, user_id: uuid.UUID | None, status: str
) -> None:
    """Drop the email if the event is over or cancelled, or the volunteer has left."""
    if not await db.scalar(
        select(EventRegistration.id)
        .join(Event, Event.id == EventRegistration.event_id)
        .where(
            Event.id == event_id,
            Event.status == "OPEN",
            Event.cancelled_at.is_(None),
            Event.end_at > now(),
            EventRegistration.volunteer_user_id == user_id,
            EventRegistration.status == status,
        )
    ):
        raise SuppressedEmail("EVENT_NOTICE_NOT_CURRENT")


async def require_current_event(
    db: AsyncSession, job: EmailJob, notification: NotificationMessage
) -> None:
    if notification.type == "EVENT_CANCELLED":
        # Useful until the event would have ended, including on its later days.
        match = CANCELLED_KEY.fullmatch(notification.idempotency_key)
        if match and await db.scalar(
            select(Event.id).where(
                Event.id == uuid.UUID(match[1]), Event.end_at <= now()
            )
        ):
            raise SuppressedEmail("EVENT_NOTICE_NOT_CURRENT")
    elif notification.type == "EVENT_REPORT_RETURN":
        match = EVENT_PATH.fullmatch(notification.action_path or "")
        if match and await db.scalar(
            select(EventReport.id).where(
                EventReport.event_id == uuid.UUID(match[1]),
                EventReport.status == "SUBMITTED",
            )
        ):
            raise SuppressedEmail("EVENT_NOTICE_NOT_CURRENT")  # Already corrected.
    elif status := PLACE_NOTICES.get(notification.type):
        match = EVENT_PATH.fullmatch(notification.action_path or "")
        if match:
            await _require_place(db, uuid.UUID(match[1]), job.recipient_user_id, status)


async def _event_facts(
    db: AsyncSession, notification: NotificationMessage
) -> tuple[tuple[str, str], ...]:
    """Current details for system event notices; never includes the meeting link."""
    if notification.type == "EVENT_CANCELLED":
        # Its button opens the events list because volunteers cannot open the event.
        match = CANCELLED_KEY.fullmatch(notification.idempotency_key)
    elif notification.type.startswith("EVENT_"):
        match = EVENT_PATH.fullmatch(notification.action_path or "")
    else:
        match = None
    if not match:
        return ()
    row = (
        await db.execute(
            select(
                Event.title,
                Event.start_at,
                Event.end_at,
                Event.timezone_name,
                Event.participation_format,
                Event.venue_name,
                Event.address,
            ).where(Event.id == uuid.UUID(match[1]))
        )
    ).one_or_none()
    return event_facts(*row) if row else ()


async def event_reminder(
    db: AsyncSession, job: EmailJob, settings: Settings
) -> EmailTemplate:
    """List only events that are still ahead and still have this volunteer's place."""
    if await db.scalar(
        select(NotificationPreference.id).where(
            NotificationPreference.user_id == job.recipient_user_id,
            NotificationPreference.category == "EVENT",
            NotificationPreference.email.is_(False),
        )
    ):
        raise SuppressedEmail("PREFERENCE_DISABLED")
    current = []
    for message_id in EventReminderContext.model_validate(job.context).message_ids:
        message = await db.get(NotificationMessage, message_id)
        match = EVENT_PATH.fullmatch(message.action_path or "") if message else None
        if not message or not match:
            continue
        if await db.scalar(
            select(EventRegistration.id)
            .join(Event, Event.id == EventRegistration.event_id)
            .where(
                Event.id == uuid.UUID(match[1]),
                Event.status == "OPEN",
                Event.cancelled_at.is_(None),
                Event.start_at > now(),
                EventRegistration.volunteer_user_id == job.recipient_user_id,
                EventRegistration.status == "REGISTERED",
            )
        ):
            current.append((message, await _event_facts(db, message)))
    if not current:
        raise SuppressedEmail("REMINDER_NOT_CURRENT")
    if len(current) > 1:
        return event_reminders_email(
            [
                (facts, settings.frontend_url + str(message.action_path))
                for message, facts in current
            ]
        )
    message, facts = current[0]
    content = notification_email(
        message.email_subject or message.title,
        message.email_body or message.body,
        settings.frontend_url + str(message.action_path),
    )
    return with_notification_copy(content, message.type, facts)


async def event_update(
    db: AsyncSession, job: EmailJob, settings: Settings
) -> EmailTemplate:
    """Describe every edit made while the email waited, with the current details."""
    if await db.scalar(
        select(NotificationPreference.id).where(
            NotificationPreference.user_id == job.recipient_user_id,
            NotificationPreference.category == "EVENT",
            NotificationPreference.email.is_(False),
        )
    ):
        raise SuppressedEmail("PREFERENCE_DISABLED")
    context = EventUpdateContext.model_validate(job.context)
    await _require_place(db, context.event_id, job.recipient_user_id, "REGISTERED")
    messages = [
        message
        for message_id in context.message_ids
        if (message := await db.get(NotificationMessage, message_id))
    ]
    if not messages:
        raise SuppressedEmail("NOTIFICATION_UNAVAILABLE")
    latest = messages[-1]
    changes = dict.fromkeys(message.email_body or message.body for message in messages)
    content = notification_email(
        latest.email_subject or latest.title,
        "\n\n".join(changes),
        settings.frontend_url + str(latest.action_path),
    )
    return with_notification_copy(content, latest.type, await _event_facts(db, latest))
