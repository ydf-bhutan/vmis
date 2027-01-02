import uuid

from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.events.models import EventRegistration, EventSessionAttendance
from app.modules.users.models import GenderCode, User, UserProfile
from app.shared import PaginationParams, paginate_statement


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


async def user_event_registration(
    db: AsyncSession, event_id: uuid.UUID, user_id: uuid.UUID
):
    return await db.scalar(
        select(EventRegistration).where(
            EventRegistration.event_id == event_id,
            EventRegistration.volunteer_user_id == user_id,
        )
    )


async def user_registration_statuses_by_event(
    db: AsyncSession, event_ids: list[uuid.UUID], user_id: uuid.UUID
) -> dict[uuid.UUID, str]:
    if not event_ids:
        return {}
    rows = await db.execute(
        select(EventRegistration.event_id, EventRegistration.status).where(
            EventRegistration.event_id.in_(event_ids),
            EventRegistration.volunteer_user_id == user_id,
        )
    )
    return {event_id: status for event_id, status in rows}


async def event_participants(
    db: AsyncSession,
    event_id: uuid.UUID,
    pagination: PaginationParams,
    *,
    search: str | None,
    attendance_status: str | None,
    registration_status: str | None,
    session_id: uuid.UUID | None = None,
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
    if registration_status != "WAITLISTED":
        query = query.where(EventRegistration.status != "WAITLISTED")
    if registration_status:
        query = query.where(EventRegistration.status == registration_status)
    if session_id is not None:
        query = query.outerjoin(
            EventSessionAttendance,
            and_(
                EventSessionAttendance.registration_id == EventRegistration.id,
                EventSessionAttendance.event_session_id == session_id,
            ),
        )
    if attendance_status:
        query = query.where(EventRegistration.status == "REGISTERED")
        if session_id is not None and attendance_status == "REVIEW_REQUIRED":
            query = query.where(
                EventSessionAttendance.attendance_review_required.is_(True)
            )
        elif session_id is not None and attendance_status == "NOT_MARKED":
            query = query.where(
                or_(
                    EventSessionAttendance.id.is_(None),
                    and_(
                        EventSessionAttendance.attendance_status == "NOT_MARKED",
                        EventSessionAttendance.attendance_review_required.is_(False),
                    ),
                )
            )
        elif session_id is not None:
            query = query.where(
                EventSessionAttendance.attendance_status == attendance_status,
                EventSessionAttendance.attendance_review_required.is_(False),
            )
        elif attendance_status == "REVIEW_REQUIRED":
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
        selectinload(EventRegistration.volunteer).selectinload(User.profile),
        selectinload(EventRegistration.session_attendance).selectinload(
            EventSessionAttendance.session
        ),
    )
    if registration_status == "WAITLISTED":
        query = query.where(EventRegistration.waitlisted_at.is_not(None)).order_by(
            EventRegistration.waitlisted_at, EventRegistration.id
        )
    else:
        query = query.order_by(
            EventRegistration.status.desc(),
            UserProfile.last_name,
            UserProfile.first_name,
            User.email,
        )
    return await paginate_statement(db, query, pagination)


async def event_session_attendance_summary(
    db: AsyncSession, event_id: uuid.UUID, session_id: uuid.UUID
) -> dict[str, int | uuid.UUID]:
    row = (
        await db.execute(
            select(
                func.count(EventRegistration.id),
                func.count(EventRegistration.id).filter(
                    EventSessionAttendance.attendance_status == "PRESENT",
                    EventSessionAttendance.attendance_review_required.is_(False),
                ),
                func.count(EventRegistration.id).filter(
                    EventSessionAttendance.attendance_status == "ABSENT",
                    EventSessionAttendance.attendance_review_required.is_(False),
                ),
                func.count(EventRegistration.id).filter(
                    or_(
                        EventSessionAttendance.id.is_(None),
                        and_(
                            EventSessionAttendance.attendance_status == "NOT_MARKED",
                            EventSessionAttendance.attendance_review_required.is_(
                                False
                            ),
                        ),
                    )
                ),
                func.count(EventRegistration.id).filter(
                    EventSessionAttendance.attendance_review_required.is_(True)
                ),
            )
            .select_from(EventRegistration)
            .join(User, User.id == EventRegistration.volunteer_user_id)
            .outerjoin(
                EventSessionAttendance,
                and_(
                    EventSessionAttendance.registration_id == EventRegistration.id,
                    EventSessionAttendance.event_session_id == session_id,
                ),
            )
            .where(
                EventRegistration.event_id == event_id,
                EventRegistration.status == "REGISTERED",
                User.deleted_at.is_(None),
            )
        )
    ).one()
    return {
        "session_id": session_id,
        "registered_count": row[0],
        "present_count": row[1],
        "absent_count": row[2],
        "not_marked_count": row[3],
        "review_count": row[4],
    }


async def event_participant(
    db: AsyncSession, event_id: uuid.UUID, registration_id: uuid.UUID
):
    return await db.scalar(
        select(EventRegistration)
        .join(User, User.id == EventRegistration.volunteer_user_id)
        .where(
            EventRegistration.event_id == event_id,
            EventRegistration.id == registration_id,
            EventRegistration.status != "WAITLISTED",
            User.deleted_at.is_(None),
        )
        .options(selectinload(EventRegistration.volunteer).selectinload(User.profile))
        .options(
            selectinload(EventRegistration.session_attendance).selectinload(
                EventSessionAttendance.session
            )
        )
    )
