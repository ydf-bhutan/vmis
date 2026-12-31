import uuid
from datetime import UTC, datetime
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import distinct, exists, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.services.capture import capture
from app.modules.events.models import (
    Event,
    EventCertificate,
    EventCertificateRequest,
    EventFeedback,
    EventRegistration,
    EventReport,
    EventSession,
    EventSessionFile,
)
from app.modules.events.repositories.events import get_event
from app.modules.events.schemas import (
    EventCancelInput,
    EventRead,
    EventServiceHoursInput,
)
from app.modules.events.services.attendance_finalization import (
    flag_missing_checkouts_for_review,
)
from app.modules.events.services.event_access import (
    require_event_management_access,
    require_owner_or_admin,
)
from app.modules.events.services.event_edit_notices import (
    notify_recipients,
    other_team_members,
)
from app.modules.events.services.event_status import event_status
from app.modules.events.services.event_views import event_read
from app.modules.events.services.settings import mark_finalized
from app.modules.notifications.schemas.notification import (
    NotificationSend,
    subject_line,
)
from app.modules.notifications.services.reviews import mark_review_handled
from app.modules.service_hours.models import (
    CoordinatorServiceContribution,
    ServiceHourRecord,
)
from app.modules.service_hours.services.service_hours import verify_attendance_hours
from app.modules.users.repositories.users import undeleted_user_exists


async def update_event_service_hours(
    db: AsyncSession,
    event_id: uuid.UUID,
    data: EventServiceHoursInput,
    actor_id: uuid.UUID,
) -> EventRead:
    event = await get_event(db, event_id, lock=True)
    if event is None:
        raise HTTPException(404, "Event not found")
    await require_owner_or_admin(db, event, actor_id)
    if event.cancelled_at is not None or event.status in {"CANCELLED", "ARCHIVED"}:
        raise HTTPException(409, "Service hours cannot be changed for this event")
    if event.sessions:
        raise HTTPException(
            409, "Credited hours for this event are set in its daily schedule"
        )
    if event.start_at is None or event.end_at is None:
        raise HTTPException(409, "Set the event schedule before its service hours")
    scheduled_hours = Decimal(
        str((event.end_at - event.start_at).total_seconds())
    ) / Decimal(3600)
    if data.service_hours > scheduled_hours:
        raise HTTPException(
            422, "Credited service hours cannot exceed the scheduled event duration"
        )
    verified_count = await db.scalar(
        select(func.count(ServiceHourRecord.id)).where(
            ServiceHourRecord.event_id == event.id,
            ServiceHourRecord.status == "VERIFIED",
        )
    )
    if verified_count:
        raise HTTPException(
            409, "Event service hours cannot change after volunteer hours are verified"
        )
    previous_hours = event.service_hours
    event.service_hours = data.service_hours
    present_registrations = (
        await db.scalars(
            select(EventRegistration)
            .where(
                EventRegistration.event_id == event.id,
                EventRegistration.status == "REGISTERED",
                EventRegistration.attendance_status == "PRESENT",
                EventRegistration.attendance_review_resolved.is_(True),
            )
            .order_by(EventRegistration.volunteer_user_id)
            .with_for_update()
        )
    ).all()
    for registration in present_registrations:
        await verify_attendance_hours(db, event, registration, actor_id)
    if previous_hours != event.service_hours:
        await capture(
            db,
            actor_user_id=actor_id,
            action="EVENT_SERVICE_HOURS_UPDATED",
            entity_type="event",
            entity_id=event.id,
            changes={
                "before": {
                    "service_hours": format(previous_hours, ".2f")
                    if previous_hours is not None
                    else None
                },
                "after": {"service_hours": format(event.service_hours, ".2f")},
                "count": len(present_registrations),
            },
        )
    await db.commit()
    saved = await get_event(db, event.id)
    assert saved is not None
    return event_read(saved)


async def _registration_event(
    db: AsyncSession,
    event_id: uuid.UUID,
    actor_id: uuid.UUID,
    now: datetime,
    *,
    lock: bool = True,
) -> Event:
    event = await get_event(db, event_id, lock=lock)
    if event is None:
        raise HTTPException(404, "Event not found")
    await require_event_management_access(db, event, actor_id)
    if (
        event.status != "OPEN"
        or event.published_at is None
        or event.cancelled_at is not None
        or event.start_at is None
        or event.start_at <= now
    ):
        raise HTTPException(
            409, "Registration can only change for upcoming published events"
        )
    if any(
        request.request_type == "CHANGE" and request.status == "PENDING"
        for request in event.approval_requests
    ):
        raise HTTPException(
            409, "Resolve the pending change request before changing registration"
        )
    return event


def _open_deadline(event: Event, now: datetime) -> datetime:
    if event.registration_closes_at is None or event.registration_closes_at <= now:
        raise HTTPException(409, "Registration is already closed")
    return event.registration_closes_at


def _held_deadline(event: Event, now: datetime) -> datetime:
    scheduled = event.registration_scheduled_closes_at
    if scheduled is None:
        raise HTTPException(
            409,
            "Registration was not closed early. Edit the event to change its deadline.",
        )
    start_at = event.start_at
    assert start_at is not None  # Checked by _registration_event.
    if scheduled <= now or scheduled > start_at:
        raise HTTPException(
            409,
            "The original registration deadline no longer fits the event. Edit the event to set a new deadline.",
        )
    return scheduled


async def check_registration_change(
    db: AsyncSession, event_id: uuid.UUID, actor_id: uuid.UUID, *, reopen: bool
) -> tuple[Event, datetime]:
    """Whether registration can close or reopen now, and its deadline. Reads only."""
    now = datetime.now(UTC)
    event = await _registration_event(db, event_id, actor_id, now, lock=False)
    deadline = _held_deadline(event, now) if reopen else _open_deadline(event, now)
    return event, deadline


async def close_event_registration(
    db: AsyncSession, event_id: uuid.UUID, actor_id: uuid.UUID
) -> EventRead:
    """Stop new registrations now; current registrations and the waitlist stay."""
    now = datetime.now(UTC)
    event = await _registration_event(db, event_id, actor_id, now)
    scheduled = _open_deadline(event, now)
    event.registration_scheduled_closes_at = scheduled
    event.registration_closes_at = now
    await capture(
        db,
        actor_user_id=actor_id,
        action="REGISTRATION_CLOSED",
        entity_type="event",
        entity_id=event.id,
        changes={"scheduled_closes_at": scheduled.isoformat()},
    )
    await db.commit()
    saved = await get_event(db, event_id)
    assert saved is not None
    return event_read(saved)


async def reopen_event_registration(
    db: AsyncSession, event_id: uuid.UUID, actor_id: uuid.UUID
) -> EventRead:
    """Restore the deadline held back by closing registration early."""
    now = datetime.now(UTC)
    event = await _registration_event(db, event_id, actor_id, now)
    scheduled = _held_deadline(event, now)
    event.registration_closes_at = scheduled
    event.registration_scheduled_closes_at = None
    await capture(
        db,
        actor_user_id=actor_id,
        action="REGISTRATION_REOPENED",
        entity_type="event",
        entity_id=event.id,
        changes={"registration_closes_at": scheduled.isoformat()},
    )
    await db.commit()
    saved = await get_event(db, event_id)
    assert saved is not None
    return event_read(saved)


async def cancel_event(
    db: AsyncSession,
    event_id: uuid.UUID,
    data: EventCancelInput,
    actor_id: uuid.UUID,
) -> EventRead:
    event = await get_event(db, event_id, lock=True)
    if event is None:
        raise HTTPException(404, "Event not found")
    await require_owner_or_admin(db, event, actor_id)
    if event_status(event, 0) not in {"OPEN", "PENDING_APPROVAL"}:
        raise HTTPException(409, "Only a published or pending event can be cancelled")
    event.status = "CANCELLED"
    event.cancelled_at = datetime.now(UTC)
    event.cancellation_reason = data.reason
    recipient_ids = list(
        await db.scalars(
            select(distinct(EventRegistration.volunteer_user_id)).where(
                EventRegistration.event_id == event.id,
                EventRegistration.status.in_(["REGISTERED", "WAITLISTED"]),
            )
        )
    )
    reason = data.reason.strip()
    if len(reason) > 9000:
        reason = reason[:8999].rstrip() + "…"
    notification_body = f'The event "{event.title}" was cancelled. Reason: {reason}'
    if recipient_ids:
        await notify_recipients(
            db,
            NotificationSend(
                type="EVENT_CANCELLED",
                category="EVENT",
                title="Event cancelled",
                body=notification_body,
                recipient_ids=[recipient_ids[0]],
                channels=["IN_APP", "EMAIL"],
                email_subject=subject_line(f"Event cancelled: {event.title}"),
                email_body=notification_body,
                action_path="/dashboard/volunteer-events",
                idempotency_key=f"event-cancelled:{event.id}",
            ),
            recipient_ids,
            urgent=True,
        )
    team_ids = await other_team_members(db, event, actor_id)
    if team_ids:
        await notify_recipients(
            db,
            NotificationSend(
                type="EVENT_TEAM_CANCELLED",
                category="EVENT",
                title="An event you help run was cancelled",
                body=notification_body,
                recipient_ids=[team_ids[0]],
                channels=["IN_APP", "EMAIL"],
                email_subject=subject_line(f"Event cancelled: {event.title}"),
                action_path=f"/dashboard/events/{event.id}",
                idempotency_key=f"event-team-cancelled:{event.id}",
            ),
            team_ids,
            urgent=True,
        )
    await mark_review_handled(db, "event_submission", event.id)
    for item in event.approval_requests:
        if item.request_type == "CHANGE" and item.status == "PENDING":
            await mark_review_handled(db, "event_change", item.id)
    await capture(
        db,
        actor_user_id=actor_id,
        action="EVENT_CANCELLED",
        entity_type="event",
        entity_id=event.id,
        target={"name": event.title},
        changes={"status": event.status},
    )
    await db.commit()
    saved = await get_event(db, event_id)
    assert saved is not None
    return event_read(saved)


async def archive_event(
    db: AsyncSession, event_id: uuid.UUID, actor_id: uuid.UUID
) -> EventRead:
    event = await get_event(db, event_id, lock=True)
    if event is None:
        raise HTTPException(404, "Event not found")
    await require_owner_or_admin(db, event, actor_id)
    # Finalizing (stored as ARCHIVED) locks attendance and service hours. A
    # cancelled event is already locked, so finalizing it would add nothing.
    if event_read(event).status != "COMPLETED":
        raise HTTPException(409, "Only completed events can be finalized")
    await flag_missing_checkouts_for_review(db, event)
    unresolved_reviews = await db.scalar(
        select(
            exists().where(
                EventRegistration.event_id == event.id,
                EventRegistration.status == "REGISTERED",
                undeleted_user_exists(EventRegistration.volunteer_user_id),
                EventRegistration.attendance_review_required.is_(True),
            )
        )
    )
    if unresolved_reviews:
        raise HTTPException(
            409,
            "Resolve attendance records requiring coordinator review before finalizing",
        )
    await mark_finalized(db, event, actor_id)
    await db.commit()
    saved = await get_event(db, event_id)
    assert saved is not None
    return event_read(saved)


async def protected_event_ids(
    db: AsyncSession, event_ids: list[uuid.UUID]
) -> set[uuid.UUID]:
    if not event_ids:
        return set()
    records = (
        EventRegistration,
        EventFeedback,
        EventReport,
        ServiceHourRecord,
        CoordinatorServiceContribution,
        EventCertificate,
        EventCertificateRequest,
    )
    return set(
        await db.scalars(
            select(Event.id).where(
                Event.id.in_(event_ids),
                or_(
                    *(
                        exists().where(record.event_id == Event.id)
                        for record in records
                    ),
                    select(EventSessionFile.file_id)
                    .select_from(EventSessionFile)
                    .join(
                        EventSession,
                        EventSession.id == EventSessionFile.event_session_id,
                    )
                    .where(EventSession.event_id == Event.id)
                    .exists(),
                ),
            )
        )
    )


async def delete_event(
    db: AsyncSession,
    event_id: uuid.UUID,
    actor_id: uuid.UUID,
    *,
    drafts_only: bool = False,
) -> None:
    event = await get_event(db, event_id, lock=True)
    if event is None or (
        event.status == "REJECTED" and event.created_by_user_id != actor_id
    ):
        raise HTTPException(404, "Event not found")
    await require_owner_or_admin(db, event, actor_id)
    if drafts_only and event.status not in {"DRAFT", "REJECTED"}:
        raise HTTPException(409, "Only draft or rejected events can be deleted here")
    if event.status in {"ARCHIVED", "PENDING_APPROVAL"} or (
        event.status != "CANCELLED"
        and any(request.status == "PENDING" for request in event.approval_requests)
    ):
        raise HTTPException(409, "This event cannot be deleted in its current state")
    if await protected_event_ids(db, [event.id]):
        raise HTTPException(
            409,
            "This event has registration history or event records and cannot be deleted",
        )
    try:
        await capture(
            db,
            actor_user_id=actor_id,
            action="DELETED",
            entity_type="event",
            entity_id=event.id,
            changes={"before": {"status": event.status}, "after": None},
        )
        await db.delete(event)
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            409, "This event has related records and cannot be deleted"
        ) from None
