import uuid
from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.modules.audit.services.capture import capture
from app.modules.emails.templates.formatting import event_start
from app.modules.events.models import EventRegistration
from app.modules.events.repositories.events import get_event
from app.modules.events.repositories.registrations import user_event_registration
from app.modules.events.schemas import EventRegistrationResult
from app.modules.events.services.event_edit_notices import notify_recipients
from app.modules.events.services.opportunities import volunteer_audience_matches
from app.modules.events.services.participants import (
    registration_result,
    require_participant,
)
from app.modules.events.services.scheduling import schedule_conflict
from app.modules.events.services.waitlist import promote_next_waitlisted
from app.modules.notifications.schemas.notification import NotificationSend


async def register_for_event(
    db: AsyncSession,
    event_id: uuid.UUID,
    user_id: uuid.UUID,
    *,
    settings: Settings | None = None,
    join_waitlist: bool = False,
) -> EventRegistrationResult:
    event = await get_event(db, event_id, lock=True)
    if event is None or event.published_at is None or event.cancelled_at is not None:
        raise HTTPException(404, "Event is not available for registration")
    registration = await user_event_registration(db, event_id, user_id)
    if registration and registration.status == "REGISTERED":
        if join_waitlist:
            raise HTTPException(409, "You are already registered for this event")
        return registration_result(registration)
    if registration and registration.status == "WAITLISTED":
        if join_waitlist:
            return registration_result(registration)
        raise HTTPException(409, "You are already on the waitlist")
    if not await volunteer_audience_matches(db, event, user_id):
        raise HTTPException(404, "Event is not available for registration")
    now = datetime.now(UTC)
    if not event.end_at or event.end_at <= now:
        raise HTTPException(409, "Registration is closed because the event has ended")
    if event.status != "OPEN":
        raise HTTPException(404, "Event is not available for registration")
    if not event.registration_closes_at or event.registration_closes_at < now:
        raise HTTPException(409, "Registration deadline has passed")
    basis = await require_participant(db, event, user_id, settings or get_settings())
    registered_count = await db.scalar(
        select(func.count(EventRegistration.id)).where(
            EventRegistration.event_id == event_id,
            EventRegistration.status == "REGISTERED",
        )
    )
    is_full = event.capacity is not None and (registered_count or 0) >= event.capacity
    if is_full and not join_waitlist:
        raise HTTPException(409, "This event is full")
    join_waitlist = join_waitlist and is_full
    if not join_waitlist:
        conflict = await schedule_conflict(
            db, event.id, event, user_id, personal=True, registering=True
        )
        if conflict:
            raise HTTPException(409, conflict)
    if registration:
        registration.status = "WAITLISTED" if join_waitlist else "REGISTERED"
        registration.participation_basis = basis
        registration.attendance_status = "NOT_MARKED"
        registration.attendance_review_required = False
        registration.attendance_review_resolved = False
        registration.registered_at = now
        registration.waitlisted_at = now if join_waitlist else None
        registration.cancelled_at = None
        registration.cancellation_reason = None
        registration.check_in_at = None
        registration.check_out_at = None
    else:
        registration = EventRegistration(
            event_id=event_id,
            volunteer_user_id=user_id,
            registered_at=now,
            status="WAITLISTED" if join_waitlist else "REGISTERED",
            waitlisted_at=now if join_waitlist else None,
            participation_basis=basis,
        )
        db.add(registration)
    if join_waitlist:
        await db.flush()
        await notify_recipients(
            db,
            NotificationSend(
                type="EVENT_WAITLISTED",
                category="EVENT",
                title="Added to event waitlist",
                body=f'You joined the waitlist for "{event.title}". We will notify you if a place opens.',
                recipient_ids=[user_id],
                channels=["IN_APP"],
                action_path=f"/dashboard/volunteer-events/{event.id}",
                idempotency_key=f"event-waitlist:{event.id}:{user_id}:{now.isoformat()}",
            ),
            [user_id],
        )
    else:
        starts = (
            f" It starts on {event_start(event.start_at, event.timezone_name)}."
            if event.start_at and event.start_at > now
            else ""
        )
        await notify_recipients(
            db,
            NotificationSend(
                type="EVENT_REGISTERED",
                category="EVENT",
                title="You are registered",
                body=f'Your place at "{event.title}" is confirmed.{starts}',
                recipient_ids=[user_id],
                channels=["IN_APP"],
                action_path=f"/dashboard/volunteer-events/{event.id}",
                idempotency_key=f"event-registered:{event.id}:{user_id}:{now.isoformat()}",
            ),
            [user_id],
        )
    await db.flush()
    await capture(
        db,
        actor_user_id=user_id,
        action="EVENT_WAITLISTED" if join_waitlist else "EVENT_REGISTERED",
        entity_type="event_registration",
        entity_id=registration.id,
        changes={"event_id": str(event.id), "status": registration.status},
    )
    await db.commit()
    await db.refresh(registration)
    return registration_result(registration)


async def cancel_my_registration(
    db: AsyncSession,
    event_id: uuid.UUID,
    user_id: uuid.UUID,
    reason: str | None,
    *,
    settings: Settings | None = None,
) -> None:
    event = await get_event(db, event_id, lock=True)
    if event is None:
        raise HTTPException(404, "Event not found")
    registration = await user_event_registration(db, event_id, user_id)
    if registration is None:
        raise HTTPException(404, "Registration not found")
    if registration.status == "CANCELLED":
        return
    was_registered = registration.status == "REGISTERED"
    if was_registered and not reason:
        raise HTTPException(
            422, "A reason is required to withdraw a confirmed registration"
        )
    if event.start_at and event.start_at <= datetime.now(UTC):
        raise HTTPException(
            409, "Registration cannot be cancelled after the event starts"
        )
    registration.status = "CANCELLED"
    registration.cancelled_at = datetime.now(UTC)
    registration.cancellation_reason = reason
    registration.waitlisted_at = None
    await db.flush()
    if was_registered and event.status == "OPEN" and event.cancelled_at is None:
        await promote_next_waitlisted(db, event, settings or get_settings())
    await capture(
        db,
        actor_user_id=user_id,
        action="REGISTRATION_CANCELLED",
        entity_type="event_registration",
        entity_id=registration.id,
        changes={"event_id": str(event.id), "status": registration.status},
    )
    await db.commit()
