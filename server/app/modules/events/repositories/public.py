import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.event_types.models.event_type import EventType
from app.modules.events.models import Event
from app.shared import PaginationParams
from app.shared.responses import paginate_mappings


def public_event_visibility(now: datetime):
    return (
        (Event.visibility_scope == "ALL_VOLUNTEERS")
        & (Event.status == "OPEN")
        & (Event.published_at <= now)
        & Event.cancelled_at.is_(None)
        & Event.archived_at.is_(None)
        & Event.completed_at.is_(None)
        & (Event.end_at > now)
    )


def _public_events(now: datetime):
    return (
        select(
            Event.id,
            Event.title,
            EventType.name.label("event_type_name"),
            Event.start_at,
            Event.end_at,
            Event.timezone_name,
            Event.participation_format,
            Event.registration_closes_at,
            Event.banner_file_id,
            Event.banner_theme,
        )
        .join(EventType)
        .where(public_event_visibility(now))
    )


async def public_event_detail(db: AsyncSession, event_id: uuid.UUID, *, now: datetime):
    query = (
        _public_events(now)
        .add_columns(Event.description, Event.venue_name, Event.min_age, Event.max_age)
        .where(
            Event.id == event_id,
            Event.start_at.is_not(None),
            Event.registration_closes_at.is_not(None),
        )
    )
    return (await db.execute(query)).mappings().one_or_none()


async def public_upcoming_events(
    db: AsyncSession, pagination: PaginationParams, *, now: datetime
):
    query = (
        _public_events(now)
        .where(Event.start_at > now, Event.registration_closes_at >= now)
        .order_by(Event.start_at, Event.id)
    )
    return await paginate_mappings(db, query, pagination)
