import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import case, false, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from sqlalchemy.sql.elements import ColumnElement

from app.db.models import register_models

register_models()

from app.modules.event_types.models.event_type import EventType
from app.modules.events.models import (
    Event,
    EventDzongkhag,
    EventFeedback,
    EventFile,
    EventFocusArea,
    EventGnhPillar,
    EventOrganization,
    EventRegistration,
    EventReport,
    EventReportFile,
    EventRequiredSkill,
    EventSaved,
    EventSdg,
)
from app.modules.events.schemas import EventSummary
from app.modules.users.models import GenderCode, User, UserProfile
from app.shared import PaginationParams, paginate_statement

EVENT_LOAD = (
    selectinload(Event.event_type),
    selectinload(Event.skill_links).selectinload(EventRequiredSkill.skill),
    selectinload(Event.focus_area_links).selectinload(EventFocusArea.focus_area),
    selectinload(Event.sdg_links).selectinload(EventSdg.sdg),
    selectinload(Event.gnh_pillar_links).selectinload(EventGnhPillar.gnh_pillar),
    selectinload(Event.organization_links).selectinload(EventOrganization.organization),
    selectinload(Event.dzongkhag_links).selectinload(EventDzongkhag.dzongkhag),
    selectinload(Event.banner_image_file),
    selectinload(Event.file_links).selectinload(EventFile.file),
    selectinload(Event.approval_requests),
)


async def get_event(db: AsyncSession, event_id: uuid.UUID, *, lock: bool = False):
    query = select(Event).where(Event.id == event_id).options(*EVENT_LOAD)
    if lock:
        query = query.with_for_update()
    return await db.scalar(query)


async def get_event_report(db: AsyncSession, event_id: uuid.UUID):
    return await db.scalar(
        select(EventReport)
        .where(EventReport.event_id == event_id)
        .options(
            selectinload(EventReport.attachments).selectinload(EventReportFile.file)
        )
    )


async def list_event_reports(
    db: AsyncSession,
    pagination: PaginationParams,
    *,
    actor_id: uuid.UUID,
    is_admin: bool,
    search: str | None,
    event_status: str | None = None,
):
    query = (
        select(EventReport)
        .join(Event, Event.id == EventReport.event_id)
        .join(EventType, EventType.id == Event.event_type_id)
        .options(selectinload(EventReport.event).selectinload(Event.event_type))
    )
    if not is_admin:
        query = query.where(Event.created_by_user_id == actor_id)
    else:
        query = query.outerjoin(
            User, User.id == EventReport.submitted_by_user_id
        ).outerjoin(UserProfile, UserProfile.user_id == User.id)
    if search and search.strip():
        term = f"%{search.strip()}%"
        search_fields = [Event.title.ilike(term), EventType.name.ilike(term)]
        if is_admin:
            search_fields.extend(
                [User.email.ilike(term), UserProfile.full_name.ilike(term)]
            )
        query = query.where(or_(*search_fields))
    if event_status:
        query = query.where(Event.status == event_status)
    query = query.order_by(EventReport.submitted_at.desc(), EventReport.id.desc())
    return await paginate_statement(db, query, pagination)


async def get_event_feedback(
    db: AsyncSession, event_id: uuid.UUID, user_id: uuid.UUID, *, lock: bool = False
):
    query = select(EventFeedback).where(
        EventFeedback.event_id == event_id,
        EventFeedback.volunteer_user_id == user_id,
    )
    if lock:
        query = query.with_for_update()
    return await db.scalar(
        query.options(selectinload(EventFeedback.volunteer).selectinload(User.profile))
    )


async def list_event_feedback(
    db: AsyncSession,
    event_id: uuid.UUID,
    pagination: PaginationParams,
    *,
    search: str | None = None,
    rating: int | None = None,
    has_comment: bool = False,
    sort_by: str = "newest",
):
    query = (
        select(EventFeedback)
        .join(User, User.id == EventFeedback.volunteer_user_id)
        .outerjoin(UserProfile, UserProfile.user_id == User.id)
        .where(EventFeedback.event_id == event_id, User.deleted_at.is_(None))
        .options(selectinload(EventFeedback.volunteer).selectinload(User.profile))
    )
    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.where(
            or_(
                User.email.ilike(term),
                UserProfile.full_name.ilike(term),
                EventFeedback.content.ilike(term),
            )
        )
    if rating is not None:
        query = query.where(EventFeedback.overall_rating == rating)
    if has_comment:
        query = query.where(
            EventFeedback.content.is_not(None),
            func.length(func.trim(EventFeedback.content)) > 0,
        )
    if sort_by == "oldest":
        query = query.order_by(EventFeedback.submitted_at.asc(), EventFeedback.id)
    elif sort_by == "lowest_rating":
        query = query.order_by(
            EventFeedback.overall_rating.asc(),
            EventFeedback.submitted_at.desc(),
            EventFeedback.id,
        )
    elif sort_by == "highest_rating":
        query = query.order_by(
            EventFeedback.overall_rating.desc(),
            EventFeedback.submitted_at.desc(),
            EventFeedback.id,
        )
    else:
        query = query.order_by(EventFeedback.submitted_at.desc(), EventFeedback.id)
    return await paginate_statement(db, query, pagination)


async def summarize_event_feedback(db: AsyncSession, event_id: uuid.UUID):
    rating_columns = (
        EventFeedback.overall_rating,
        EventFeedback.organization_rating,
        EventFeedback.relevance_rating,
        EventFeedback.safety_rating,
    )
    columns: list[ColumnElement[Any]] = [func.count(EventFeedback.id)]
    for rating_column in rating_columns:
        columns.append(func.avg(rating_column))
        columns.extend(
            func.count(case((rating_column == value, 1))) for value in range(1, 6)
        )
    row = (
        await db.execute(
            select(*columns)
            .join(User, User.id == EventFeedback.volunteer_user_id)
            .where(
                EventFeedback.event_id == event_id,
                User.deleted_at.is_(None),
            )
        )
    ).one()
    summary: dict[str, object] = {"total_responses": int(row[0] or 0)}
    rating_names = (
        "overall_rating",
        "organization_rating",
        "relevance_rating",
        "safety_rating",
    )
    for index, name in enumerate(rating_names):
        offset = 1 + index * 6
        average = row[offset]
        summary[name] = {
            "average": round(float(average), 2) if average is not None else None,
            "distribution": [int(row[offset + value] or 0) for value in range(1, 6)],
        }
    return summary


async def list_my_feedback_events(
    db: AsyncSession, user_id: uuid.UUID, pagination: PaginationParams
):
    query = (
        select(EventRegistration)
        .join(Event, Event.id == EventRegistration.event_id)
        .where(
            EventRegistration.volunteer_user_id == user_id,
            EventRegistration.status == "REGISTERED",
            EventRegistration.attendance_status == "PRESENT",
            Event.cancelled_at.is_(None),
            or_(
                Event.status.in_(("COMPLETED", "ARCHIVED")),
                (Event.status == "OPEN") & (Event.end_at <= datetime.now(UTC)),
            ),
        )
        .options(
            selectinload(EventRegistration.event).selectinload(Event.event_type),
        )
        .order_by(Event.end_at.desc(), Event.id)
    )
    return await paginate_statement(db, query, pagination)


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
            EventRegistration.status == "REGISTERED",
            Event.cancelled_at.is_(None),
            Event.published_at.is_not(None),
        )
        .options(
            selectinload(EventRegistration.event).selectinload(Event.event_type),
            selectinload(EventRegistration.event).selectinload(Event.banner_image_file),
            selectinload(EventRegistration.event).selectinload(Event.registrations),
        )
    )
    event_finished = or_(
        Event.status.in_(("COMPLETED", "ARCHIVED")),
        Event.end_at <= now,
    )
    if period == "UPCOMING":
        query = query.where(Event.start_at > now, ~event_finished)
    elif period == "COMPLETED":
        query = query.where(event_finished)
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


async def feedback_for_events(
    db: AsyncSession, event_ids: list[uuid.UUID], user_id: uuid.UUID
):
    if not event_ids:
        return {}
    rows = await db.scalars(
        select(EventFeedback)
        .where(
            EventFeedback.event_id.in_(event_ids),
            EventFeedback.volunteer_user_id == user_id,
        )
        .options(selectinload(EventFeedback.volunteer).selectinload(User.profile))
    )
    return {row.event_id: row for row in rows}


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
):
    now = datetime.now(UTC)
    query = (
        select(Event).join(EventType).join(User, Event.created_by_user_id == User.id)
    )
    conditions = []
    if not is_admin:
        own_events = Event.created_by_user_id == actor_id
        conditions.append(
            or_(own_events, Event.status == "PENDING_APPROVAL")
            if can_review
            else own_events
        )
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
    if search and search.strip():
        term = f"%{search.strip()}%"
        conditions.append(
            or_(
                Event.title.ilike(term),
                Event.venue_name.ilike(term),
                EventType.name.ilike(term),
                User.email.ilike(term),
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
    if not is_admin:
        query = query.where(
            or_(
                Event.created_by_user_id == actor_id, Event.status == "PENDING_APPROVAL"
            )
            if can_review
            else Event.created_by_user_id == actor_id
        )
    return list(await db.scalars(query))


async def summary(
    db: AsyncSession,
    *,
    actor_id: uuid.UUID,
    is_admin: bool,
    can_review: bool,
) -> EventSummary:
    now = datetime.now(UTC)
    total = func.count(Event.id).filter(Event.status != "ARCHIVED")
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
        & (Event.end_at > now)
        & Event.capacity.is_not(None)
        & (Event.capacity <= registered_count)
    )
    awaiting = func.count(Event.id).filter(Event.status == "PENDING_APPROVAL")
    completed = func.count(Event.id).filter(
        (Event.status == "COMPLETED")
        | ((Event.status == "OPEN") & (Event.end_at <= now))
    )
    cancelled = func.count(Event.id).filter(Event.status == "CANCELLED")
    statement = select(total, opened, full, awaiting, completed, cancelled)
    if not is_admin:
        own_events = Event.created_by_user_id == actor_id
        statement = statement.where(
            or_(own_events, Event.status == "PENDING_APPROVAL")
            if can_review
            else own_events
        )
    values = (await db.execute(statement)).one()
    return EventSummary(
        total=values[0],
        open=values[1],
        full=values[2],
        awaiting_approval=values[3],
        completed=values[4],
        cancelled=values[5],
    )


async def participant_counts(
    db: AsyncSession, event_ids: list[uuid.UUID]
) -> dict[uuid.UUID, tuple[int, int]]:
    if not event_ids:
        return {}
    rows = await db.execute(
        select(
            EventRegistration.event_id,
            func.count(EventRegistration.id).filter(
                EventRegistration.status == "REGISTERED"
            ),
            func.count(EventRegistration.id).filter(
                (EventRegistration.status == "REGISTERED")
                & (EventRegistration.attendance_status == "PRESENT")
                & (EventRegistration.attendance_review_required.is_(False))
            ),
        )
        .where(EventRegistration.event_id.in_(event_ids))
        .group_by(EventRegistration.event_id)
    )
    return {row[0]: (row[1], row[2]) for row in rows}


async def participant_summary_counts(
    db: AsyncSession, event_id: uuid.UUID
) -> tuple[int, int, int, int, int, dict[str, int]]:
    registered = EventRegistration.status == "REGISTERED"
    active_profile = User.deleted_at.is_(None)
    row = (
        await db.execute(
            select(
                func.count(EventRegistration.id).filter(registered),
                func.count(EventRegistration.id).filter(
                    EventRegistration.status == "CANCELLED"
                ),
                func.count(EventRegistration.id).filter(
                    registered
                    & (EventRegistration.attendance_status == "PRESENT")
                    & EventRegistration.attendance_review_required.is_(False)
                ),
                func.count(EventRegistration.id).filter(
                    registered
                    & (EventRegistration.attendance_status == "ABSENT")
                    & EventRegistration.attendance_review_required.is_(False)
                ),
                func.count(EventRegistration.id).filter(
                    registered & EventRegistration.attendance_review_required.is_(True)
                ),
                func.count(EventRegistration.id).filter(
                    registered
                    & active_profile
                    & (UserProfile.gender == GenderCode.FEMALE)
                ),
                func.count(EventRegistration.id).filter(
                    registered
                    & active_profile
                    & (UserProfile.gender == GenderCode.MALE)
                ),
                func.count(EventRegistration.id).filter(
                    registered
                    & active_profile
                    & (UserProfile.gender == GenderCode.OTHER)
                ),
                func.count(EventRegistration.id).filter(
                    registered
                    & active_profile
                    & (
                        UserProfile.gender.is_(None)
                        | (UserProfile.gender == GenderCode.PREFER_NOT_TO_SAY)
                    )
                ),
            )
            .select_from(EventRegistration)
            .outerjoin(User, User.id == EventRegistration.volunteer_user_id)
            .outerjoin(UserProfile, UserProfile.user_id == User.id)
            .where(EventRegistration.event_id == event_id)
        )
    ).one()
    return (
        row[0],
        row[1],
        row[2],
        row[3],
        row[4],
        {
            "FEMALE": row[5],
            "MALE": row[6],
            "OTHER": row[7],
            "UNSPECIFIED": row[8],
        },
    )


async def event_report_participant_counts(
    db: AsyncSession, event_id: uuid.UUID
) -> tuple[int, dict[str, int]]:
    confirmed = (
        (EventRegistration.status == "REGISTERED")
        & (EventRegistration.attendance_status == "PRESENT")
        & EventRegistration.attendance_review_required.is_(False)
        & User.deleted_at.is_(None)
    )
    row = (
        await db.execute(
            select(
                func.count(EventRegistration.id).filter(confirmed),
                func.count(EventRegistration.id).filter(
                    confirmed & (UserProfile.gender == GenderCode.FEMALE)
                ),
                func.count(EventRegistration.id).filter(
                    confirmed & (UserProfile.gender == GenderCode.MALE)
                ),
                func.count(EventRegistration.id).filter(
                    confirmed & (UserProfile.gender == GenderCode.OTHER)
                ),
                func.count(EventRegistration.id).filter(
                    confirmed
                    & (
                        UserProfile.gender.is_(None)
                        | (UserProfile.gender == GenderCode.PREFER_NOT_TO_SAY)
                    )
                ),
            )
            .select_from(EventRegistration)
            .outerjoin(User, User.id == EventRegistration.volunteer_user_id)
            .outerjoin(UserProfile, UserProfile.user_id == User.id)
            .where(EventRegistration.event_id == event_id)
        )
    ).one()
    return row[0], {
        "FEMALE": row[1],
        "MALE": row[2],
        "OTHER": row[3],
        "UNSPECIFIED": row[4],
    }


async def volunteer_opportunities(
    db: AsyncSession,
    pagination: PaginationParams,
    *,
    user_id: uuid.UUID,
    organization_id: uuid.UUID | None,
    location_ids: set[uuid.UUID],
    search: str | None,
    audience: str = "ALL",
    saved_only: bool = False,
):
    now = datetime.now(UTC)
    query = select(Event).join(EventType).options(*EVENT_LOAD)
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
            Event.start_at > now,
            or_(
                Event.registration_closes_at >= now,
                Event.registrations.any(
                    (EventRegistration.volunteer_user_id == user_id)
                    & (EventRegistration.status == "REGISTERED")
                ),
            ),
        )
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
    if audience == "ORGANIZATION":
        query = query.where(
            Event.organization_links.any(
                EventOrganization.organization_id == organization_id
            )
            if organization_id
            else false()
        )
    elif audience == "DESIGNATED":
        audience_matches = []
        if organization_id:
            audience_matches.append(
                Event.organization_links.any(
                    EventOrganization.organization_id == organization_id
                )
            )
        if location_ids:
            audience_matches.append(
                Event.dzongkhag_links.any(EventDzongkhag.dzongkhag_id.in_(location_ids))
            )
        query = query.where(or_(*audience_matches) if audience_matches else false())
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


async def user_event_registration(
    db: AsyncSession, event_id: uuid.UUID, user_id: uuid.UUID
):
    return await db.scalar(
        select(EventRegistration).where(
            EventRegistration.event_id == event_id,
            EventRegistration.volunteer_user_id == user_id,
        )
    )


async def registered_event_ids(
    db: AsyncSession, event_ids: list[uuid.UUID], user_id: uuid.UUID
) -> set[uuid.UUID]:
    if not event_ids:
        return set()
    return set(
        (
            await db.scalars(
                select(EventRegistration.event_id).where(
                    EventRegistration.event_id.in_(event_ids),
                    EventRegistration.volunteer_user_id == user_id,
                    EventRegistration.status == "REGISTERED",
                )
            )
        ).all()
    )


async def event_participants(
    db: AsyncSession,
    event_id: uuid.UUID,
    pagination: PaginationParams,
    *,
    search: str | None,
    attendance_status: str | None,
    registration_status: str | None,
):
    query = (
        select(EventRegistration)
        .join(User, User.id == EventRegistration.volunteer_user_id)
        .outerjoin(UserProfile, UserProfile.user_id == User.id)
        .where(
            EventRegistration.event_id == event_id,
            User.deleted_at.is_(None),
        )
    )
    if registration_status:
        query = query.where(EventRegistration.status == registration_status)
    if attendance_status:
        query = query.where(EventRegistration.status == "REGISTERED")
        if attendance_status == "REVIEW_REQUIRED":
            query = query.where(EventRegistration.attendance_review_required.is_(True))
        else:
            query = query.where(
                EventRegistration.attendance_status == attendance_status,
                EventRegistration.attendance_review_required.is_(False),
            )
    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.where(
            or_(
                User.email.ilike(term),
                UserProfile.full_name.ilike(term),
                UserProfile.first_name.ilike(term),
                UserProfile.last_name.ilike(term),
            )
        )
    query = query.options(
        selectinload(EventRegistration.volunteer).selectinload(User.profile)
    ).order_by(
        EventRegistration.status.desc(),
        UserProfile.last_name,
        UserProfile.first_name,
        User.email,
    )
    return await paginate_statement(db, query, pagination)


async def event_participant(
    db: AsyncSession, event_id: uuid.UUID, registration_id: uuid.UUID
):
    return await db.scalar(
        select(EventRegistration)
        .join(User, User.id == EventRegistration.volunteer_user_id)
        .where(
            EventRegistration.event_id == event_id,
            EventRegistration.id == registration_id,
            User.deleted_at.is_(None),
        )
        .options(selectinload(EventRegistration.volunteer).selectinload(User.profile))
    )
