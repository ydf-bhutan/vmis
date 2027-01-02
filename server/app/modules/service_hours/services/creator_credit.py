import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.events.models import (
    Event,
    EventRegistration,
    EventSession,
    EventSessionAttendance,
)
from app.modules.service_hours.services.admin_credit import counts_toward_hours
from app.modules.service_hours.services.credit_windows import duration
from app.modules.users.repositories.users import undeleted_user_exists

Interval = tuple[datetime, datetime]


def creator_credit_requirements():
    # A present registration may still have an unresolved day in a multi-day event.
    roster = (
        select(EventRegistration.id)
        .where(
            EventRegistration.event_id == Event.id,
            EventRegistration.status == "REGISTERED",
            undeleted_user_exists(EventRegistration.volunteer_user_id),
        )
        .correlate(Event)
    )
    missing_day = (
        select(EventSession.id)
        .where(
            EventSession.event_id == Event.id,
            ~select(EventSessionAttendance.id)
            .where(
                EventSessionAttendance.event_session_id == EventSession.id,
                EventSessionAttendance.registration_id == EventRegistration.id,
                EventSessionAttendance.attendance_status.in_(("PRESENT", "ABSENT")),
                EventSessionAttendance.attendance_review_required.is_(False),
            )
            .correlate(EventSession, EventRegistration)
            .exists(),
        )
        .correlate(Event, EventRegistration)
        .exists()
    )
    return (
        Event.status.in_(CONTRIBUTION_EVENT_STATUSES),
        roster.where(EventRegistration.attendance_status == "PRESENT").exists(),
        ~roster.where(
            or_(
                EventRegistration.attendance_review_required.is_(True),
                EventRegistration.attendance_status == "NOT_MARKED",
                missing_day,
            )
        ).exists(),
        Event.published_at.is_not(None),
        Event.cancelled_at.is_(None),
        Event.end_at <= datetime.now(UTC),
        Event.service_hours > 0,
        counts_toward_hours(Event.created_by_user_id, Event.start_at),
    )


def completed_creator_events(user_id: uuid.UUID):
    return (Event.created_by_user_id == user_id, *creator_credit_requirements())


async def creator_credit_eligible(db: AsyncSession, event_id: uuid.UUID) -> bool:
    return bool(
        await db.scalar(
            select(Event.id).where(Event.id == event_id, *creator_credit_requirements())
        )
    )


async def creator_earns_hours(db: AsyncSession, event_id: uuid.UUID) -> bool:
    """Whether creating this event can credit hours at all."""
    return bool(
        await db.scalar(
            select(
                counts_toward_hours(
                    Event.created_by_user_id, func.coalesce(Event.start_at, func.now())
                )
            ).where(Event.id == event_id)
        )
    )


def creator_credit_window(event_id, start, end, hours, session, remaining):
    available = remaining.get(event_id, hours)
    if session is not None:
        start, end = session.start_at, session.end_at
        available = min(available, session.service_hours)
    if start is None or available <= 0:
        return None
    credit_end = min(end, start + timedelta(hours=float(available)))
    interval = (start, credit_end)
    remaining[event_id] = remaining.get(event_id, hours) - duration([interval])
    return interval


async def creator_credit_windows(
    db: AsyncSession, user_id: uuid.UUID, event_ids: list[uuid.UUID] | None = None
) -> dict[uuid.UUID, list[Interval]]:
    statement = (
        select(
            Event.id, Event.start_at, Event.end_at, Event.service_hours, EventSession
        )
        .outerjoin(EventSession, EventSession.event_id == Event.id)
        .where(*completed_creator_events(user_id))
        .order_by(Event.id, EventSession.start_at)
    )
    if event_ids is not None:
        if not event_ids:
            return {}
        statement = statement.where(Event.id.in_(event_ids))
    rows = (await db.execute(statement)).all()
    windows: dict[uuid.UUID, list[Interval]] = {}
    remaining: dict[uuid.UUID, Decimal] = {}
    for event_id, start, end, hours, session in rows:
        interval = creator_credit_window(
            event_id, start, end, hours, session, remaining
        )
        if interval is not None:
            windows.setdefault(event_id, []).append(interval)
    return windows


CONTRIBUTION_EVENT_STATUSES = frozenset({"OPEN", "FULL", "COMPLETED", "ARCHIVED"})
