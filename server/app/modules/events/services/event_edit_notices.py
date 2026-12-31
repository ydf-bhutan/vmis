import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.modules.announcements.services.sanitizer import sanitize_html
from app.modules.emails.services.grouping import queue_event_update_emails
from app.modules.events.models import Event, EventRegistration
from app.modules.events.services.event_edits import audit_event_values
from app.modules.notifications.schemas.notification import (
    NotificationSend,
    subject_line,
)
from app.modules.notifications.services.notifications import NotificationService
from app.modules.service_hours.models import CoordinatorServiceContribution

# What a registered volunteer plans around. Edits to other fields stay quiet.
VOLUNTEER_CHANGE_LABELS = {
    "start_at": "date or time",
    "end_at": "date or time",
    "sessions": "date or time",
    "timezone_name": "date or time",
    "participation_format": "place or meeting link",
    "venue_name": "place or meeting link",
    "meeting_platform": "place or meeting link",
    "meeting_platform_name": "place or meeting link",
    "meeting_link": "place or meeting link",
    "allowance_provided": "allowance",
    "allowance_amount": "allowance",
    "allowance_payment_basis": "allowance",
    "service_hours": "service hours",
    "description": "description",
    "attachment_file_ids": "attached document",
}


# Changes that can affect travel plans; these emails are not held back.
PLAN_CHANGES = {"date or time", "place or meeting link"}


async def notify_volunteers_of_edit(
    db: AsyncSession, event: Event, actor_id: uuid.UUID, before: dict
) -> None:
    """Tell registered volunteers what an edit or approved change altered."""
    after = audit_event_values(event)

    def differs(field: str) -> bool:
        if field in {"description", "venue_name"}:
            return sanitize_html(before[field] or "") != sanitize_html(
                after[field] or ""
            )
        return before[field] != after[field]

    changed = list(
        dict.fromkeys(
            label for field, label in VOLUNTEER_CHANGE_LABELS.items() if differs(field)
        )
    )
    renamed = before["title"] != after["title"]
    if not changed and not renamed:
        return
    recipient_ids = list(
        await db.scalars(
            select(EventRegistration.volunteer_user_id).where(
                EventRegistration.event_id == event.id,
                EventRegistration.status == "REGISTERED",
                EventRegistration.volunteer_user_id != actor_id,
            )
        )
    )
    if not recipient_ids:
        return
    body = (
        f'"{before["title"]}" is now called "{event.title}".'
        if renamed
        else f'The details of "{event.title}" were updated.'
    )
    if changed:
        body += f" Changed: {', '.join(changed)}."
    email_body = body
    body += " Review the updated event details."
    # Text and document edits are frequent and rarely alter plans, so they stay
    # in-app instead of using one email per volunteer.
    email = renamed or bool(set(changed) - {"description", "attached document"})
    notice = NotificationSend(
        type="EVENT_DETAILS_UPDATED",
        category="EVENT",
        title="Event details updated",
        body=body,
        recipient_ids=[recipient_ids[0]],
        channels=["IN_APP", "EMAIL"] if email else ["IN_APP"],
        action_path=f"/dashboard/volunteer-events/{event.id}",
        email_subject=subject_line(f"Event details updated: {event.title}"),
        email_body=email_body,
        idempotency_key=f"event-edited:{event.id}:{uuid.uuid4()}",
    )
    if not email or PLAN_CHANGES & set(changed):
        await notify_recipients(db, notice, recipient_ids, urgent=True)
        return
    # Other edits often come in quick succession, so they share one email.
    for start in range(0, len(recipient_ids), 500):
        chunk = recipient_ids[start : start + 500]
        sent = await NotificationService(db).send(
            notice.model_copy(update={"recipient_ids": chunk}), queue_email=False
        )
        await queue_event_update_emails(
            db,
            event.id,
            sent["message_id"],
            chunk,
            get_settings().notice_email_delay_seconds,
        )


async def notify_recipients(
    db: AsyncSession,
    data: NotificationSend,
    recipient_ids: list[uuid.UUID],
    *,
    urgent: bool = False,
) -> None:
    if not recipient_ids:
        return

    async def recipients():
        for recipient_id in recipient_ids:
            yield recipient_id

    notification = data.model_copy(update={"recipient_ids": [recipient_ids[0]]})
    async for _ in NotificationService(db).send_many(
        notification, recipients(), urgent=urgent
    ):
        pass


async def other_team_members(
    db: AsyncSession, event: Event, actor_id: uuid.UUID
) -> list[uuid.UUID]:
    """The organizer and co-managers, who can all open the event."""
    managers = await db.scalars(
        select(CoordinatorServiceContribution.user_id).where(
            CoordinatorServiceContribution.event_id == event.id,
            CoordinatorServiceContribution.manages_event.is_(True),
        )
    )
    return sorted({event.created_by_user_id, *managers} - {actor_id})
