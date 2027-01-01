import uuid
from datetime import UTC, datetime

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.event_types.models.event_type import EventType
from app.modules.events.models import (
    Event,
    EventApprovalRequest,
    EventAudienceUser,
    EventDzongkhag,
    EventFile,
    EventFocusArea,
    EventGnhPillar,
    EventOrganization,
    EventRegistration,
    EventRequiredSkill,
    EventSdg,
)
from app.modules.events.repositories.access import draft_visible, managed_event
from app.modules.events.schemas import EventSummary
from app.modules.users.models import User, UserProfile
from app.shared import PaginationParams, paginate_statement

EVENT_LOAD = (
    selectinload(Event.event_type),
    selectinload(Event.skill_links).selectinload(EventRequiredSkill.skill),
    selectinload(Event.focus_area_links).selectinload(EventFocusArea.focus_area),
    selectinload(Event.sdg_links).selectinload(EventSdg.sdg),
    selectinload(Event.gnh_pillar_links).selectinload(EventGnhPillar.gnh_pillar),
    selectinload(Event.audience_user_links).selectinload(EventAudienceUser.user),
    selectinload(Event.organization_links).selectinload(EventOrganization.organization),
    selectinload(Event.dzongkhag_links).selectinload(EventDzongkhag.dzongkhag),
    selectinload(Event.banner_image_file),
    selectinload(Event.file_links).selectinload(EventFile.file),
    selectinload(Event.approval_requests),
    selectinload(Event.sessions),
)


async def get_event(db: AsyncSession, event_id: uuid.UUID, *, lock: bool = False):
    query = select(Event).where(Event.id == event_id).options(*EVENT_LOAD)
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    return await db.scalar(query)


def _listed(
    actor_id: uuid.UUID, *, is_admin: bool, can_review: bool, mine: bool
) -> list:
    """The events a person sees in the list. Its counts use the same conditions."""
    own_events = managed_event(actor_id, read_only=True)
    conditions = [own_events] if mine else []
    if is_admin:
        conditions.append(draft_visible(actor_id))
    elif can_review and not mine:
        conditions.append(
            or_(
                own_events,
                Event.status == "PENDING_APPROVAL",
                Event.approval_requests.any(
                    (EventApprovalRequest.request_type == "CHANGE")
                    & (EventApprovalRequest.status == "PENDING")
                ),
            )
        )
    elif not mine:
        conditions.append(own_events)
    return conditions


async def list_events(
    db: AsyncSession,
    pagination: PaginationParams,
    *,
    search: str | None,
    status: str | None,
    approval_status: str | None,
    sort_by: str,
    sort_order: str,
    actor_id: uuid.UUID,
    is_admin: bool,
    can_review: bool,
    mine: bool = False,
    event_type_ids: list[uuid.UUID] | None = None,
    focus_area_ids: list[uuid.UUID] | None = None,
    sdg_ids: list[uuid.UUID] | None = None,
    gnh_pillar_ids: list[uuid.UUID] | None = None,
    participation_format: str | None = None,
    start_at_from: datetime | None = None,
    start_at_to: datetime | None = None,
):
    now = datetime.now(UTC)
    query = (
        select(Event).join(EventType).join(User, Event.created_by_user_id == User.id)
    )
    conditions = _listed(actor_id, is_admin=is_admin, can_review=can_review, mine=mine)
    if status == "COMPLETED":
        conditions.append(
            or_(
                Event.status == "COMPLETED",
                (Event.status == "OPEN") & (Event.end_at <= now),
            )
        )
    elif status in {"OPEN", "FULL"}:
        registered_count = (
            select(func.count(EventRegistration.id))
            .where(
                EventRegistration.event_id == Event.id,
                EventRegistration.status == "REGISTERED",
            )
            .scalar_subquery()
        )
        is_full = Event.capacity.is_not(None) & (Event.capacity <= registered_count)
        conditions.extend(
            [
                Event.status == "OPEN",
                (Event.end_at.is_(None)) | (Event.end_at > now),
                is_full if status == "FULL" else ~is_full,
            ]
        )
    elif status:
        conditions.append(Event.status == status)
    if approval_status:
        conditions.append(Event.approval_status == approval_status)
    if event_type_ids:
        conditions.append(Event.event_type_id.in_(event_type_ids))
    if focus_area_ids:
        conditions.append(
            Event.focus_area_links.any(EventFocusArea.focus_area_id.in_(focus_area_ids))
        )
    if sdg_ids:
        conditions.append(Event.sdg_links.any(EventSdg.sdg_id.in_(sdg_ids)))
    if gnh_pillar_ids:
        conditions.append(
            Event.gnh_pillar_links.any(EventGnhPillar.gnh_pillar_id.in_(gnh_pillar_ids))
        )
    if participation_format:
        conditions.append(Event.participation_format == participation_format)
    if start_at_from is not None:
        conditions.append(Event.start_at >= start_at_from)
    if start_at_to is not None:
        conditions.append(Event.start_at <= start_at_to)
    if search and search.strip():
        term = f"%{search.strip()}%"
        conditions.append(
            or_(
                Event.title.ilike(term),
                Event.venue_name.ilike(term),
                Event.address.ilike(term),
                EventType.name.ilike(term),
                User.email.ilike(term),
                User.profile.has(
                    or_(
                        UserProfile.full_name.ilike(term),
                        UserProfile.first_name.ilike(term),
                        UserProfile.last_name.ilike(term),
                    )
                ),
            )
        )
    if conditions:
        query = query.where(*conditions)
    column = Event.start_at if sort_by == "start_at" else Event.created_at
    query = query.order_by(
        column.desc() if sort_order == "desc" else column.asc(), Event.id
    )
    query = query.options(*EVENT_LOAD).distinct()
    return await paginate_statement(db, query, pagination)


async def list_calendar_events(
    db: AsyncSession,
    range_start: datetime,
    range_end: datetime,
    *,
    actor_id: uuid.UUID,
    is_admin: bool,
    can_review: bool,
):
    query = (
        select(Event)
        .where(
            Event.start_at.is_not(None),
            Event.start_at < range_end,
            or_(Event.end_at.is_(None), Event.end_at > range_start),
        )
        .options(*EVENT_LOAD)
        .order_by(Event.start_at, Event.id)
    )
    if is_admin:
        query = query.where(draft_visible(actor_id))
    else:
        query = query.where(
            or_(
                managed_event(actor_id, read_only=True),
                Event.status == "PENDING_APPROVAL",
            )
            if can_review
            else managed_event(actor_id, read_only=True)
        )
    return list(await db.scalars(query))


async def summary(
    db: AsyncSession,
    *,
    actor_id: uuid.UUID,
    is_admin: bool,
    can_review: bool = False,
    mine: bool = False,
) -> EventSummary:
    now = datetime.now(UTC)
    total = func.count(Event.id)
    registered_count = (
        select(func.count(EventRegistration.id))
        .where(
            EventRegistration.event_id == Event.id,
            EventRegistration.status == "REGISTERED",
        )
        .scalar_subquery()
    )
    opened = func.count(Event.id).filter(
        (Event.status == "OPEN")
        & ((Event.end_at.is_(None)) | (Event.end_at > now))
        & or_(Event.capacity.is_(None), Event.capacity > registered_count)
    )
    full = func.count(Event.id).filter(
        (Event.status == "OPEN")
        & ((Event.end_at.is_(None)) | (Event.end_at > now))
        & Event.capacity.is_not(None)
        & (Event.capacity <= registered_count)
    )
    awaiting = func.count(Event.id).filter(Event.status == "PENDING_APPROVAL")
    completed = func.count(Event.id).filter(
        (Event.status == "COMPLETED")
        | ((Event.status == "OPEN") & (Event.end_at <= now))
    )
    cancelled = func.count(Event.id).filter(Event.status == "CANCELLED")
    statement = select(total, opened, full, awaiting, completed, cancelled).where(
        *_listed(actor_id, is_admin=is_admin, can_review=can_review, mine=mine)
    )
    values = (await db.execute(statement)).one()
    # Attendance is reviewed only by the people who run the event.
    scope = (
        managed_event(actor_id, read_only=True)
        if mine or not is_admin
        else draft_visible(actor_id)
    )
    attendance_query = (
        select(func.count(EventRegistration.id))
        .select_from(EventRegistration)
        .join(Event, Event.id == EventRegistration.event_id)
        .where(
            EventRegistration.status == "REGISTERED",
            EventRegistration.attendance_review_required.is_(True),
            Event.cancelled_at.is_(None),
        )
    )
    attendance_query = attendance_query.where(scope)
    attendance_to_review = await db.scalar(attendance_query)
    return EventSummary(
        total=values[0],
        open=values[1],
        full=values[2],
        awaiting_approval=values[3],
        completed=values[4],
        cancelled=values[5],
        attendance_to_review=attendance_to_review or 0,
    )
