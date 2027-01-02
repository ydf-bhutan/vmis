from datetime import UTC, datetime

from sqlalchemy import case, exists, func, or_, select, true, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.audit.services.capture import capture
from app.modules.events.models import (
    Event,
    EventRegistration,
    EventSession,
    EventSessionAttendance,
)
from app.modules.events.repositories.events import get_event
from app.modules.events.services.event_status import event_status
from app.modules.users.repositories.users import undeleted_user_exists


async def flag_missing_checkouts_for_review(db: AsyncSession, event: Event) -> None:
    """Materialize unresolved attendance in the caller's transaction."""
    if event.cancelled_at is not None or event.attendance_finalized_at is not None:
        return
    previous_status = event.status
    event.attendance_finalized_at = datetime.now(UTC)
    if event.status == "OPEN":
        event.status = "COMPLETED"
    if event.completed_at is None:
        event.completed_at = event.end_at
    await capture(
        db,
        actor_user_id=None,
        system_name="Event completion",
        action="EVENT_COMPLETED",
        entity_type="event",
        entity_id=event.id,
        target={"name": event.title},
        changes={
            "before": {"status": previous_status},
            "after": {"status": event.status},
        },
    )
    registration = EventRegistration
    attendance = EventSessionAttendance
    registered = (
        registration.event_id == event.id,
        registration.status == "REGISTERED",
        undeleted_user_exists(registration.volunteer_user_id),
    )
    if not event.sessions:
        await db.execute(
            update(registration)
            .where(
                *registered,
                registration.attendance_review_resolved.is_(False),
                registration.attendance_review_required.is_(False),
                registration.attendance_status != "ABSENT",
                registration.check_out_at.is_(None),
            )
            .values(attendance_status="NOT_MARKED", attendance_review_required=True)
        )
        return

    # Fill gaps and mark incomplete check-ins in one statement. The unique key
    # keeps this safe to repeat and the conflict predicate preserves decisions.
    insert_attendance = insert(attendance).from_select(
        [
            "id",
            "event_id",
            "event_session_id",
            "registration_id",
            "attendance_review_required",
        ],
        select(
            func.gen_random_uuid(),
            registration.event_id,
            EventSession.id,
            registration.id,
            true(),
        )
        .join(EventSession, EventSession.event_id == registration.event_id)
        .where(*registered),
        include_defaults=False,
    )
    await db.execute(
        insert_attendance.on_conflict_do_update(
            constraint="uq_session_attendance_registration",
            set_={"attendance_review_required": True},
            where=(
                (attendance.attendance_status == "NOT_MARKED")
                & attendance.attendance_review_required.is_(False)
            ),
        )
    )
    unresolved = exists().where(
        attendance.registration_id == registration.id,
        attendance.attendance_review_required.is_(True),
    )
    present = exists().where(
        attendance.registration_id == registration.id,
        attendance.attendance_status == "PRESENT",
    )
    status = case((present, "PRESENT"), (unresolved, "NOT_MARKED"), else_="ABSENT")
    await db.execute(
        update(registration)
        .where(
            *registered,
            or_(
                registration.attendance_status.is_distinct_from(status),
                registration.attendance_review_required.is_distinct_from(unresolved),
                registration.attendance_review_resolved.is_distinct_from(~unresolved),
            ),
        )
        .values(
            attendance_status=status,
            attendance_review_required=unresolved,
            attendance_review_resolved=~unresolved,
        )
        .execution_options(synchronize_session=False)
    )


async def refresh_completed_attendance(db: AsyncSession, event: Event) -> None:
    if (
        event.attendance_finalized_at is not None
        or event.cancelled_at is not None
        or event_status(event, 0) != "COMPLETED"
    ):
        return
    # Use the same event-first lock order as staff corrections, QR and issuance.
    locked = await get_event(db, event.id, lock=True)
    if locked is not None and event_status(locked, 0) == "COMPLETED":
        await flag_missing_checkouts_for_review(db, locked)
    await db.commit()


async def finalize_due_event_attendance(db: AsyncSession, *, limit: int = 20) -> int:
    """Finalize a bounded batch. PostgreSQL assigns work between concurrent ticks."""
    due = list(
        await db.scalars(
            select(Event)
            .where(
                Event.attendance_finalized_at.is_(None),
                Event.published_at.is_not(None),
                Event.cancelled_at.is_(None),
                Event.status.in_(("OPEN", "COMPLETED")),
                Event.end_at <= datetime.now(UTC),
            )
            .options(selectinload(Event.sessions))
            .order_by(Event.end_at, Event.id)
            .limit(limit)
            .with_for_update(skip_locked=True)
        )
    )
    for event in due:
        await flag_missing_checkouts_for_review(db, event)
    await db.commit()
    return len(due)
