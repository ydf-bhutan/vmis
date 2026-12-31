import uuid
from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.modules.audit.services.capture import capture
from app.modules.events.models import Event, EventRegistration
from app.modules.events.repositories.events import get_event
from app.modules.events.schemas import (
    EventWaitlistPromotionInput,
    EventWaitlistPromotionRead,
)
from app.modules.events.services.event_access import require_event_management_access
from app.modules.events.services.event_edit_notices import notify_recipients
from app.modules.events.services.opportunities import volunteer_audience_matches
from app.modules.events.services.participants import require_participant
from app.modules.events.services.scheduling import schedule_conflict
from app.modules.notifications.schemas.notification import (
    NotificationSend,
    subject_line,
)
from app.modules.users.models import User


async def promote_next_waitlisted(
    db: AsyncSession,
    event: Event,
    settings: Settings,
    *,
    promotion_limit: int = 1,
    examined_limit: int | None = None,
) -> int:
    now = datetime.now(UTC)
    examined = 0
    promoted = 0
    while True:
        if examined_limit is not None and examined >= examined_limit:
            return promoted
        registration = await db.scalar(
            select(EventRegistration)
            .join(User, User.id == EventRegistration.volunteer_user_id)
            .where(
                User.deleted_at.is_(None),
                EventRegistration.event_id == event.id,
                EventRegistration.status == "WAITLISTED",
                EventRegistration.waitlisted_at.is_not(None),
            )
            .order_by(EventRegistration.waitlisted_at, EventRegistration.id)
            .limit(1)
            .with_for_update(of=EventRegistration)
        )
        if registration is None:
            return promoted
        examined += 1
        uid = registration.volunteer_user_id
        basis = None
        if await volunteer_audience_matches(db, event, uid):
            try:
                basis = await require_participant(db, event, uid, settings)
            except HTTPException:
                basis = None
        conflict = None
        if basis is not None:
            conflict = await schedule_conflict(db, event.id, event, uid)
        if basis is None or conflict:
            registration.status = "CANCELLED"
            registration.cancelled_at = now
            registration.waitlisted_at = None
            reason = (
                "another event conflicts with the schedule"
                if conflict
                else "you did not meet the requirements when a place opened"
            )
            await notify_recipients(
                db,
                NotificationSend(
                    type="EVENT_WAITLIST_CONFLICT"
                    if conflict
                    else "EVENT_WAITLIST_INELIGIBLE",
                    category="EVENT",
                    title="Waitlist place skipped",
                    body=f'You were removed from the waitlist for "{event.title}" because {reason}.',
                    recipient_ids=[uid],
                    channels=["IN_APP"],
                    action_path="/dashboard/my-participation",
                    idempotency_key=f"waitlist-{'conflict' if conflict else 'ineligible'}:{registration.id}:{now.isoformat()}",
                ),
                [uid],
            )
            registration.cancellation_reason = (
                "Schedule conflict"
                if conflict
                else ("No longer eligible when a place became available")
            )
            await capture(
                db,
                actor_user_id=None,
                action="WAITLIST_INELIGIBLE",
                entity_type="event_registration",
                entity_id=registration.id,
                changes={"event_id": str(event.id), "status": registration.status},
                reason_code="SCHEDULE_CONFLICT" if conflict else None,
                system_name="Event waitlist",
            )
            await db.flush()
            continue
        registration.status = "REGISTERED"
        registration.participation_basis = basis
        registration.registered_at = now
        registration.waitlisted_at = None
        registration.cancelled_at = None
        registration.cancellation_reason = None
        registration.attendance_status = "NOT_MARKED"
        registration.attendance_review_required = False
        registration.attendance_review_resolved = False
        registration.check_in_at = None
        registration.check_out_at = None
        await capture(
            db,
            actor_user_id=None,
            action="WAITLIST_PROMOTED",
            entity_type="event_registration",
            entity_id=registration.id,
            changes={"event_id": str(event.id), "status": registration.status},
            system_name="Event waitlist",
        )
        await notify_recipients(
            db,
            NotificationSend(
                type="EVENT_WAITLIST_PROMOTED",
                category="EVENT",
                title="A place opened for you",
                body=f'You are now registered for "{event.title}" from the waitlist.',
                recipient_ids=[uid],
                channels=["IN_APP", "EMAIL"],
                email_subject=subject_line(f"A place opened: {event.title}"),
                email_body=f'You are now registered for "{event.title}". Your place was confirmed from the waitlist.',
                action_path=f"/dashboard/volunteer-events/{event.id}",
                idempotency_key=f"event-waitlist-promoted:{event.id}:{registration.id}:{now.isoformat()}",
            ),
            [uid],
            urgent=True,
        )
        await db.flush()
        promoted += 1
        if promoted >= promotion_limit:
            return promoted


async def promote_waitlist_prefix(
    db: AsyncSession,
    event_id: uuid.UUID,
    actor_id: uuid.UUID,
    selection: EventWaitlistPromotionInput,
    *,
    settings: Settings | None = None,
) -> EventWaitlistPromotionRead:
    event = await get_event(db, event_id, lock=True)
    if event is None:
        raise HTTPException(404, "Event not found")
    await require_event_management_access(db, event, actor_id)
    if (
        event.status != "OPEN"
        or event.cancelled_at is not None
        or not event.published_at
        or not event.start_at
        or event.start_at <= datetime.now(UTC)
    ):
        raise HTTPException(409, "Waitlist promotion is unavailable for this event")
    count = selection.count
    prefix = (
        await db.execute(
            select(EventRegistration.id, func.count().over())
            .join(User, User.id == EventRegistration.volunteer_user_id)
            .where(
                EventRegistration.event_id == event_id,
                EventRegistration.status == "WAITLISTED",
                EventRegistration.waitlisted_at.is_not(None),
                User.deleted_at.is_(None),
            )
            .order_by(EventRegistration.waitlisted_at, EventRegistration.id)
            .limit(count + 1)
        )
    ).all()
    if (
        len(prefix) < count
        or prefix[0][0] != selection.first_id
        or prefix[0][1] != selection.expected_total
    ):
        raise HTTPException(409, "The waitlist changed. Review the queue again.")
    registered = await db.scalar(
        select(func.count(EventRegistration.id)).where(
            EventRegistration.event_id == event.id,
            EventRegistration.status == "REGISTERED",
        )
    )
    registered = registered or 0
    increase = selection.increase_capacity
    if increase:
        if (
            event.capacity != increase.expected_capacity
            or registered != increase.expected_registered
        ):
            raise HTTPException(
                409, "Capacity or registrations changed. Review the waitlist again."
            )
        if any(
            request.request_type == "CHANGE" and request.status == "PENDING"
            for request in event.approval_requests
        ):
            raise HTTPException(
                409, "Resolve the pending event changes before increasing capacity."
            )
        if event.approval_status == "APPROVED":
            raise HTTPException(
                409, "Request a capacity increase through Edit event for approval."
            )
        if registered + count > 50000:
            raise HTTPException(409, "Event capacity cannot exceed 50,000.")
    available = (
        count
        if event.capacity is None or increase
        else min(count, max(0, event.capacity - registered))
    )
    promoted = (
        await promote_next_waitlisted(
            db,
            event,
            settings or get_settings(),
            promotion_limit=available,
            examined_limit=count,
        )
        if available
        else 0
    )
    # Grow only for eligible registrations that need a new place.
    if (
        increase
        and event.capacity is not None
        and registered + promoted > event.capacity
    ):
        previous_capacity = event.capacity
        event.capacity = registered + promoted
        await capture(
            db,
            actor_user_id=actor_id,
            action="WAITLIST_CAPACITY_INCREASED",
            entity_type="event",
            entity_id=event.id,
            changes={
                "previous_capacity": previous_capacity,
                "capacity": event.capacity,
                "promoted_count": promoted,
            },
        )
    # A confirmed increase may continue even when this batch fills the event.
    next_id = (
        prefix[count][0]
        if len(prefix) > count
        and (
            increase or event.capacity is None or registered + promoted < event.capacity
        )
        else None
    )
    result = EventWaitlistPromotionRead(
        promoted_count=promoted, next_id=next_id, capacity=event.capacity
    )
    await db.commit()
    return result
