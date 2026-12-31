"""Event reminders before the day, and one invitation to give feedback afterwards."""

import uuid
from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.emails.schemas.context import EventReminderContext
from app.modules.emails.schemas.job import EmailEnqueue
from app.modules.emails.services.grouping import attach_email_jobs
from app.modules.emails.services.queue import EmailService
from app.modules.emails.templates.formatting import event_start
from app.modules.events.models import (
    Event,
    EventFeedback,
    EventRegistration,
    EventSession,
)
from app.modules.notifications.models import (
    NotificationMessage,
    NotificationPreference,
    NotificationReceipt,
)
from app.modules.notifications.schemas.notification import (
    NotificationSend,
    subject_line,
)
from app.modules.notifications.services.notifications import (
    NotificationService,
    fingerprint,
)
from app.modules.users.models import User, UserStatus

REMIND_BEFORE = timedelta(hours=24)
VOLUNTEERS_PER_RUN = 500
# Attendance is often confirmed days later; older events are left alone.
INVITE_FEEDBACK_WITHIN = timedelta(days=14)
FEEDBACK_KEY = "event-feedback-open:"
KEY = "event-attendance-scan-reminder-24h:"
BHUTAN = ZoneInfo("Asia/Thimphu")


def _unreminded(now: datetime, until: datetime):
    """Registrations for upcoming events whose volunteer has no reminder yet."""
    reminded = (
        select(NotificationReceipt.id)
        .join(
            NotificationMessage,
            NotificationMessage.id == NotificationReceipt.message_id,
        )
        .where(
            NotificationReceipt.user_id == EventRegistration.volunteer_user_id,
            NotificationMessage.idempotency_key == func.concat(KEY, Event.id),
        )
        .correlate(EventRegistration, Event)
    )
    return (
        select(EventRegistration.volunteer_user_id)
        .join(Event, Event.id == EventRegistration.event_id)
        .join(User, User.id == EventRegistration.volunteer_user_id)
        .outerjoin(
            NotificationPreference,
            (NotificationPreference.user_id == User.id)
            & (NotificationPreference.category == "EVENT"),
        )
        .where(
            Event.status == "OPEN",
            Event.published_at.is_not(None),
            Event.cancelled_at.is_(None),
            Event.start_at > now,
            Event.start_at <= until,
            EventRegistration.status == "REGISTERED",
            User.status == UserStatus.ACTIVE,
            User.deleted_at.is_(None),
            # With both channels off there is no receipt to mark them as reminded.
            or_(
                NotificationPreference.id.is_(None),
                NotificationPreference.in_app.is_(True),
                NotificationPreference.email.is_(True),
            ),
            ~reminded.exists(),
        )
    )


def _reminder(event: Event, recipient_ids: list[uuid.UUID]) -> NotificationSend:
    assert event.start_at is not None
    starts = event_start(event.start_at, event.timezone_name)
    return NotificationSend(
        type="EVENT_ATTENDANCE_SCAN_REMINDER",
        category="EVENT",
        title="Event coming up: remember your QR scans",
        body=(
            f"{event.title} starts on {starts}. Remember to scan the event QR code "
            "when you arrive to check in, then scan again when you leave to check "
            "out so your participation is recorded."
        ),
        recipient_ids=recipient_ids,
        channels=["IN_APP", "EMAIL"],
        action_path=f"/dashboard/volunteer-events/{event.id}",
        email_subject=subject_line(f"Reminder: {event.title}"),
        email_body=f"This is a reminder that {event.title} starts on {starts}.",
        expires_at=event.start_at,
        idempotency_key=f"{KEY}{event.id}",
    )


async def _refresh_message(db: AsyncSession, data: NotificationSend) -> None:
    """Late registrants reuse the event's message, so keep its details current."""
    message = await db.scalar(
        select(NotificationMessage)
        .where(NotificationMessage.idempotency_key == data.idempotency_key)
        .with_for_update()
    )
    if message is None or message.fingerprint == fingerprint(data):
        return
    for name in ("title", "body", "email_subject", "email_body", "expires_at"):
        setattr(message, name, getattr(data, name))
    message.fingerprint = fingerprint(data)
    await db.flush()


async def send_upcoming_attendance_scan_reminders(
    db: AsyncSession, *, current_time: datetime | None = None
) -> int:
    """Queue reminders and return how many volunteers received one.

    A volunteer is due 24 hours before their next event, or at once when they
    register later than that. Their other events on the same day are included.
    """
    now = current_time or datetime.now(UTC)
    due = _unreminded(now, now + REMIND_BEFORE)
    if not await db.scalar(select(due.exists())):
        return 0
    # Overlapping runs would otherwise queue the same reminders twice.
    await db.execute(select(func.pg_advisory_xact_lock(90721024)))
    volunteer_ids = list(
        await db.scalars(
            due.group_by(EventRegistration.volunteer_user_id)
            .order_by(func.min(Event.start_at), EventRegistration.volunteer_user_id)
            .limit(VOLUNTEERS_PER_RUN)
        )
    )
    rows = (
        await db.execute(
            _unreminded(now, now + REMIND_BEFORE + timedelta(days=1))
            .where(EventRegistration.volunteer_user_id.in_(volunteer_ids))
            .add_columns(User.email, NotificationPreference.email, Event)
            .order_by(Event.start_at, Event.id)
        )
    ).all()
    due_days: dict[uuid.UUID, set[date]] = defaultdict(set)
    for user_id, _, _, event in rows:
        if event.start_at <= now + REMIND_BEFORE:
            due_days[user_id].add(event.start_at.astimezone(BHUTAN).date())
    events: dict[uuid.UUID, Event] = {}
    recipients: dict[uuid.UUID, list[uuid.UUID]] = defaultdict(list)
    emails: dict[uuid.UUID, tuple[str, list[uuid.UUID]]] = {}
    for user_id, address, wants_email, event in rows:
        if event.start_at.astimezone(BHUTAN).date() not in due_days[user_id]:
            continue
        events[event.id] = event
        recipients[event.id].append(user_id)
        if wants_email is not False:
            emails.setdefault(user_id, (address, []))[1].append(event.id)

    messages: dict[uuid.UUID, uuid.UUID] = {}
    for event_id, event in events.items():
        data = _reminder(event, recipients[event_id])
        await _refresh_message(db, data)
        sent = await NotificationService(db).send(data, queue_email=False)
        messages[event_id] = sent["message_id"]
    jobs = await EmailService(db).enqueue_many(
        [
            EmailEnqueue(
                recipient_email=address,
                recipient_user_id=user_id,
                template_name="EVENT_REMINDER",
                context=EventReminderContext(
                    message_ids=[messages[event_id] for event_id in event_ids]
                ).model_dump(),
                idempotency_key=f"event-reminder:{messages[event_ids[0]]}:user:{user_id}",
            )
            for user_id, (address, event_ids) in emails.items()
        ]
    )
    await attach_email_jobs(db, list(messages.values()), jobs)
    await db.commit()
    return len(volunteer_ids)


async def invite_event_feedback(
    db: AsyncSession, *, current_time: datetime | None = None
) -> int:
    """Tell volunteers marked present that they can give feedback, once per event.

    Matches the rules in `submit_event_feedback`, so the form is always open to them.
    """
    now = current_time or datetime.now(UTC)
    told = (
        select(NotificationReceipt.id)
        .join(
            NotificationMessage,
            NotificationMessage.id == NotificationReceipt.message_id,
        )
        .where(
            NotificationReceipt.user_id == EventRegistration.volunteer_user_id,
            NotificationMessage.idempotency_key == func.concat(FEEDBACK_KEY, Event.id),
        )
        .correlate(EventRegistration, Event)
    )
    answered = (
        select(EventFeedback.id)
        .where(
            EventFeedback.event_id == Event.id,
            EventFeedback.volunteer_user_id == EventRegistration.volunteer_user_id,
        )
        .correlate(EventRegistration, Event)
    )
    has_sessions = (
        select(EventSession.id)
        .where(EventSession.event_id == Event.id)
        .correlate(Event)
    )
    due = (
        select(EventRegistration.volunteer_user_id, Event)
        .join(Event, Event.id == EventRegistration.event_id)
        .join(User, User.id == EventRegistration.volunteer_user_id)
        .outerjoin(
            NotificationPreference,
            (NotificationPreference.user_id == User.id)
            & (NotificationPreference.category == "EVENT"),
        )
        .where(
            Event.status.in_(("COMPLETED", "ARCHIVED")),
            Event.cancelled_at.is_(None),
            Event.attendance_finalized_at.is_not(None),
            Event.end_at <= now,
            Event.end_at > now - INVITE_FEEDBACK_WITHIN,
            EventRegistration.status == "REGISTERED",
            EventRegistration.attendance_status == "PRESENT",
            EventRegistration.attendance_review_required.is_(False),
            or_(
                EventRegistration.attendance_review_resolved.is_(True),
                EventRegistration.check_out_at.is_not(None) & ~has_sessions.exists(),
            ),
            User.status == UserStatus.ACTIVE,
            User.deleted_at.is_(None),
            # In-app only, so there would be no receipt to mark them as told.
            or_(
                NotificationPreference.id.is_(None),
                NotificationPreference.in_app.is_(True),
            ),
            ~told.exists(),
            ~answered.exists(),
        )
        .order_by(Event.end_at, Event.id, EventRegistration.volunteer_user_id)
        .limit(VOLUNTEERS_PER_RUN)
    )
    events: dict[uuid.UUID, Event] = {}
    recipients: dict[uuid.UUID, list[uuid.UUID]] = defaultdict(list)
    for user_id, event in await db.execute(due):
        events[event.id] = event
        recipients[event.id].append(user_id)
    for event_id, event in events.items():
        data = NotificationSend(
            type="EVENT_FEEDBACK_OPEN",
            category="EVENT",
            title="How was the event?",
            body=f'Thank you for taking part in "{event.title}". Your feedback helps us plan better events.',
            recipient_ids=recipients[event_id],
            channels=["IN_APP"],
            action_path=f"/dashboard/volunteer-events/{event_id}/feedback",
            idempotency_key=f"{FEEDBACK_KEY}{event_id}",
        )
        await _refresh_message(db, data)
        await NotificationService(db).send(data)
    await db.commit()
    return sum(len(people) for people in recipients.values())
