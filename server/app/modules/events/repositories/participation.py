import uuid
from datetime import UTC, datetime

from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.event_types.models.event_type import EventType
from app.modules.events.models import (
    Event,
    EventRegistration,
    EventSession,
    EventSessionAttendance,
)
from app.shared import PaginationParams, paginate_statement


async def list_my_participation(
    db: AsyncSession,
    user_id: uuid.UUID,
    pagination: PaginationParams,
    *,
    period: str,
    search: str | None,
):
    now = datetime.now(UTC)
    query = (
        select(EventRegistration)
        .join(Event, Event.id == EventRegistration.event_id)
        .join(EventType, EventType.id == Event.event_type_id)
        .where(
            EventRegistration.volunteer_user_id == user_id,
            EventRegistration.status.in_(["REGISTERED", "WAITLISTED"]),
            Event.cancelled_at.is_(None),
            Event.published_at.is_not(None),
        )
        .options(
            selectinload(EventRegistration.event).selectinload(Event.event_type),
            selectinload(EventRegistration.event).selectinload(Event.banner_image_file),
            selectinload(EventRegistration.event).selectinload(Event.sessions),
        )
    )
    event_finished = or_(
        Event.status.in_(("COMPLETED", "ARCHIVED")),
        Event.end_at <= now,
    )
    if period == "UPCOMING":
        query = query.where(Event.start_at > now, ~event_finished)
    elif period == "COMPLETED":
        query = query.where(event_finished, EventRegistration.status == "REGISTERED")
    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.where(
            or_(
                Event.title.ilike(term),
                Event.description.ilike(term),
                Event.venue_name.ilike(term),
                Event.address.ilike(term),
                EventType.name.ilike(term),
            )
        )
    return await paginate_statement(
        db,
        query.order_by(Event.start_at.desc(), Event.id),
        pagination,
    )


async def my_participation_summary(
    db: AsyncSession, user_id: uuid.UUID, now: datetime
) -> tuple[int, int]:
    registration_scope = (
        EventRegistration.volunteer_user_id == user_id,
        Event.cancelled_at.is_(None),
        Event.published_at.is_not(None),
    )
    upcoming = await db.scalar(
        select(func.count(EventRegistration.id))
        .select_from(EventRegistration)
        .join(Event, Event.id == EventRegistration.event_id)
        .where(
            *registration_scope,
            EventRegistration.status.in_(["REGISTERED", "WAITLISTED"]),
            Event.end_at > now,
            Event.status.not_in(("COMPLETED", "ARCHIVED")),
        )
    )
    past_session_days = await db.scalar(
        select(func.count(EventSession.id))
        .select_from(EventRegistration)
        .join(Event, Event.id == EventRegistration.event_id)
        .join(EventSession, EventSession.event_id == Event.id)
        .outerjoin(
            EventSessionAttendance,
            and_(
                EventSessionAttendance.event_session_id == EventSession.id,
                EventSessionAttendance.registration_id == EventRegistration.id,
            ),
        )
        .where(
            *registration_scope,
            EventRegistration.status == "REGISTERED",
            EventSession.end_at <= now,
            or_(
                EventSessionAttendance.id.is_(None),
                EventSessionAttendance.attendance_status == "NOT_MARKED",
                EventSessionAttendance.attendance_review_required.is_(True),
            ),
        )
    )
    legacy_days = await db.scalar(
        select(func.count(EventRegistration.id))
        .select_from(EventRegistration)
        .join(Event, Event.id == EventRegistration.event_id)
        .where(
            *registration_scope,
            EventRegistration.status == "REGISTERED",
            Event.end_at <= now,
            ~Event.sessions.any(),
            or_(
                EventRegistration.attendance_status == "NOT_MARKED",
                EventRegistration.attendance_review_required.is_(True),
                and_(
                    EventRegistration.check_in_at.is_not(None),
                    EventRegistration.check_out_at.is_(None),
                    EventRegistration.attendance_review_resolved.is_(False),
                ),
            ),
        )
    )
    return int(upcoming or 0), int(past_session_days or 0) + int(legacy_days or 0)
