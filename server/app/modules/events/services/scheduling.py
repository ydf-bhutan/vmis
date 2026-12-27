"""Scheduling policy shared by registration and event management."""

from datetime import datetime, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy import BigInteger, cast, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.events.models import Event, EventRegistration, EventSession
from app.modules.events.schemas.event import EventDraftInput
from app.modules.events.services.settings import read_event_settings
from app.modules.service_hours.models import (
    CoordinatorServiceContribution as Contribution,
)

BHUTAN = ZoneInfo("Asia/Thimphu")


def conflicts(
    start: datetime,
    end: datetime,
    other_start: datetime,
    other_end: datetime,
    gap: timedelta,
) -> bool:
    if start < other_end and other_start < end:
        return True
    earlier_end, later_start = (
        (end, other_start) if end <= other_start else (other_end, start)
    )
    return (
        later_start - earlier_end < gap
        and earlier_end.astimezone(BHUTAN).date()
        == later_start.astimezone(BHUTAN).date()
    )


async def schedule_conflict(
    db: AsyncSession,
    event_id: UUID,
    schedule: Event | EventDraftInput,
    user_id: UUID,
    *,
    personal: bool = False,
) -> dict[str, str] | None:
    if not schedule.start_at or not schedule.end_at:
        return None
    # The event row lock only serializes changes to one event. Lock each person's
    # calendar until commit, failing fast to avoid deadlocks across waitlists.
    key = int.from_bytes(user_id.bytes[:8], "big", signed=True)
    if not await db.scalar(
        select(func.pg_try_advisory_xact_lock(cast(key, BigInteger)))
    ):
        raise HTTPException(
            409, "Another schedule change is in progress. Please try again."
        )
    minutes = (await read_event_settings(db)).minimum_gap_minutes
    gap = timedelta(minutes=minutes)
    windows = [(s.start_at, s.end_at) for s in schedule.sessions] or [
        (schedule.start_at, schedule.end_at)
    ]
    start = func.coalesce(EventSession.start_at, Event.start_at)
    end = func.coalesce(EventSession.end_at, Event.end_at)
    registered = select(EventRegistration.event_id).where(
        EventRegistration.volunteer_user_id == user_id,
        EventRegistration.status == "REGISTERED",
    )
    managing = select(Contribution.event_id).where(
        Contribution.user_id == user_id, Contribution.manages_event.is_(True)
    )
    rows = await db.execute(
        select(Event.id, Event.title, start, end, Event.id.in_(registered))
        .select_from(Event)
        .outerjoin(EventSession, EventSession.event_id == Event.id)
        .where(
            Event.id != event_id,
            Event.cancelled_at.is_(None),
            Event.status.in_(("PENDING_APPROVAL", "OPEN", "COMPLETED", "ARCHIVED")),
            or_(
                Event.created_by_user_id == user_id,
                Event.id.in_(managing),
                Event.id.in_(registered),
            ),
            start < schedule.end_at + gap,
            end > schedule.start_at - gap,
        )
        .order_by(start, Event.id)
    )
    for other_id, title, other_start, other_end, participant in rows:
        for first, last in windows:
            if not conflicts(first, last, other_start, other_end, gap):
                continue
            detail = "A coordinator has another event"
            if personal:
                begin = other_start.astimezone(BHUTAN)
                finish = other_end.astimezone(BHUTAN)
                detail = f'You have "{title}" from {begin:%d %b %Y, %I:%M %p} to {finish:%d %b %Y, %I:%M %p} (Bhutan time)'
            message = (
                f"Schedule conflict. {detail} that overlaps this event."
                if first < other_end and other_start < last
                else f"Schedule conflict. {detail}. Allow at least {minutes} minutes between events on the same day."
            )
            result = {"code": "SCHEDULE_CONFLICT", "message": message}
            if personal:
                result["related_path"] = (
                    "/dashboard/my-participation"
                    if participant
                    else f"/dashboard/events/{other_id}"
                )
            return result
    return None


async def check_coordinators(
    db: AsyncSession,
    event: Event,
    actor_id: UUID,
    proposal: EventDraftInput | None = None,
) -> None:
    managers = await db.scalars(
        select(Contribution.user_id).where(
            Contribution.event_id == event.id, Contribution.manages_event.is_(True)
        )
    )
    for user_id in sorted({event.created_by_user_id, *managers}):
        conflict = await schedule_conflict(
            db, event.id, proposal or event, user_id, personal=user_id == actor_id
        )
        if conflict:
            raise HTTPException(409, conflict)
