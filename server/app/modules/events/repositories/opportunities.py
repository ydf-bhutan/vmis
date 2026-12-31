import uuid
from datetime import UTC, datetime

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.event_types.models.event_type import EventType
from app.modules.events.models import (
    Event,
    EventAudienceUser,
    EventDzongkhag,
    EventOrganization,
    EventRegistration,
    EventSaved,
)
from app.shared import PaginationParams, paginate_statement


async def volunteer_opportunities(
    db: AsyncSession,
    pagination: PaginationParams,
    *,
    user_id: uuid.UUID,
    organization_ids: set[uuid.UUID],
    location_ids: set[uuid.UUID],
    search: str | None,
    audience: str = "ALL",
    saved_only: bool = False,
    participation_format: str | None = None,
):
    now = datetime.now(UTC)
    query = (
        select(Event)
        .join(EventType)
        .options(selectinload(Event.event_type), selectinload(Event.banner_image_file))
    )
    if saved_only:
        query = query.where(
            Event.status.in_(("OPEN", "COMPLETED", "ARCHIVED")),
            Event.published_at.is_not(None),
            Event.cancelled_at.is_(None),
            Event.id.in_(
                select(EventSaved.event_id).where(
                    EventSaved.volunteer_user_id == user_id
                )
            ),
        )
    else:
        query = query.where(
            Event.status == "OPEN",
            Event.published_at.is_not(None),
            Event.cancelled_at.is_(None),
            Event.end_at > now,
            or_(
                Event.registration_closes_at >= now,
                Event.registrations.any(
                    (EventRegistration.volunteer_user_id == user_id)
                    & (EventRegistration.status == "REGISTERED")
                ),
            ),
        )
    if participation_format:
        query = query.where(Event.participation_format == participation_format)
    query = query.order_by(Event.start_at, Event.id)
    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.where(
            or_(
                Event.title.ilike(term),
                Event.description.ilike(term),
                EventType.name.ilike(term),
            )
        )
    organization_match = Event.organization_links.any(
        EventOrganization.organization_id.in_(organization_ids)
    )
    designated = or_(
        organization_match,
        Event.dzongkhag_links.any(EventDzongkhag.dzongkhag_id.in_(location_ids)),
        Event.audience_user_links.any(EventAudienceUser.user_id == user_id),
    )
    if audience == "ORGANIZATION":
        query = query.where(organization_match)
    elif audience == "DESIGNATED":
        query = query.where(Event.visibility_scope == "RESTRICTED", designated)
    else:
        query = query.where(or_(Event.visibility_scope == "ALL_VOLUNTEERS", designated))
    return await paginate_statement(db, query, pagination)


async def saved_event_ids(
    db: AsyncSession, event_ids: list[uuid.UUID], user_id: uuid.UUID
) -> set[uuid.UUID]:
    if not event_ids:
        return set()
    return set(
        (
            await db.scalars(
                select(EventSaved.event_id).where(
                    EventSaved.event_id.in_(event_ids),
                    EventSaved.volunteer_user_id == user_id,
                )
            )
        ).all()
    )


async def get_saved_event(
    db: AsyncSession, event_id: uuid.UUID, user_id: uuid.UUID, *, lock: bool = False
):
    query = select(EventSaved).where(
        EventSaved.event_id == event_id,
        EventSaved.volunteer_user_id == user_id,
    )
    if lock:
        query = query.with_for_update()
    return await db.scalar(query)
