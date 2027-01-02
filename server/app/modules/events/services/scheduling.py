"""Scheduling policy shared by registration and event management."""

from datetime import datetime, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy import BigInteger, cast, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.events.models import Event, EventRegistration, EventSession
from app.modules.events.schemas.draft import EventDraftInput
from app.modules.events.schemas.session import EventScheduleCheck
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
    event_id: UUID | None,
    schedule: Event | EventDraftInput | EventScheduleCheck,
    user_id: UUID,
    *,
    personal: bool = False,
    registering: bool = False,
    preview: bool = False,
) -> dict[str, str] | None:
    if not schedule.start_at or not schedule.end_at:
        return None
    # The event row lock only serializes changes to one event. Lock each person's
    # calendar until commit, failing fast to avoid deadlocks across waitlists.
    key = int.from_bytes(user_id.bytes[:8], "big", signed=True)
    if not preview and not await db.scalar(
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
            overlap = first < other_end and other_start < last
            gap_label = {1: "1 minute", 60: "1 hour"}.get(minutes, f"{minutes} minutes")
            if registering and overlap:
                role = "registered for" if participant else "coordinating"
                detail = f"You’re already {role} “{title}” at this time."
            elif registering:
                detail = (
                    f"You need at least {gap_label} between this event and “{title}”."
                )
            elif personal:
                begin = other_start.astimezone(BHUTAN)
                finish = other_end.astimezone(BHUTAN)
                if begin.date() == finish.date():
                    start_label = begin.strftime(
                        "%I:%M" if begin.hour // 12 == finish.hour // 12 else "%I:%M %p"
                    ).lstrip("0")
                    end_label = finish.strftime("%I:%M %p").lstrip("0")
                    period = f"{begin:%d %b %Y}, {start_label}–{end_label}"
                else:
                    period = f"{begin:%d %b %Y, %I:%M %p} – {finish:%d %b %Y, %I:%M %p}"
                if overlap:
                    detail = (
                        f"This time overlaps with “{title}” ({period} GMT+6). "
                        "Choose a different time."
                    )
                else:
                    detail = (
                        f"Leave at least {gap_label} between this event "
                        f"and “{title}” ({period} GMT+6)."
                    )
            elif overlap:
                detail = "A coordinator is busy at this time. Choose a different time."
            else:
                detail = f"A coordinator needs at least {gap_label} between events."
            message = f"Schedule conflict. {detail}"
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
    proposal: EventDraftInput | EventScheduleCheck | None = None,
    *,
    preview: bool = False,
) -> None:
    managers = await db.scalars(
        select(Contribution.user_id).where(
            Contribution.event_id == event.id, Contribution.manages_event.is_(True)
        )
    )
    for user_id in sorted({event.created_by_user_id, *managers}):
        conflict = await schedule_conflict(
            db,
            event.id,
            proposal or event,
            user_id,
            personal=user_id == actor_id,
            preview=preview,
        )
        if conflict:
            raise HTTPException(409, conflict)
