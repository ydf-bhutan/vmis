import uuid
from collections.abc import Iterable
from typing import Literal, cast

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.modules.events.models import Event, EventRegistration
from app.modules.events.repositories import access as access_repo
from app.modules.events.repositories import registrations as registrations_repo
from app.modules.events.repositories.events import get_event
from app.modules.events.repositories.registrations import (
    event_participants,
    user_event_registration,
)
from app.modules.events.schemas import (
    EventRegistrationRead,
    EventRegistrationResult,
    EventSessionAttendanceRead,
)
from app.modules.events.services.attendance_finalization import (
    refresh_completed_attendance,
)
from app.modules.events.services.event_access import require_event_visible
from app.modules.files.constants import FileStatus
from app.modules.files.models.file import File
from app.modules.files.policies.access import FileActor
from app.modules.users.models import User, UserProfile, UserStatus
from app.modules.volunteers.services import eligibility


def registration_result(registration: EventRegistration) -> EventRegistrationResult:
    return EventRegistrationResult(
        id=registration.id,
        event_id=registration.event_id,
        status=cast(Literal["REGISTERED", "WAITLISTED"], registration.status),
        registered_at=registration.registered_at,
    )


async def waitlist_position(
    db: AsyncSession, event_id: uuid.UUID, user_id: uuid.UUID
) -> int | None:
    registration = await user_event_registration(db, event_id, user_id)
    if registration is None or registration.status != "WAITLISTED":
        return None
    ahead = await db.scalar(
        select(func.count(EventRegistration.id)).where(
            EventRegistration.event_id == event_id,
            EventRegistration.status == "WAITLISTED",
            EventRegistration.waitlisted_at.is_not(None),
            (EventRegistration.waitlisted_at < registration.waitlisted_at)
            | (
                (EventRegistration.waitlisted_at == registration.waitlisted_at)
                & (EventRegistration.id < registration.id)
            ),
        )
    )
    return (ahead or 0) + 1


def participant_read(registration: EventRegistration) -> EventRegistrationRead:
    volunteer = registration.volunteer
    profile = volunteer.profile
    name = (
        profile.full_name
        if profile and profile.full_name
        else " ".join(
            part
            for part in (
                profile.first_name if profile else None,
                profile.last_name if profile else None,
            )
            if part
        )
        or volunteer.email
    )
    return EventRegistrationRead(
        id=registration.id,
        event_id=registration.event_id,
        volunteer_user_id=volunteer.id,
        volunteer_name=name,
        email=volunteer.email,
        phone=profile.phone if profile else None,
        gender=profile.gender.value if profile and profile.gender else None,
        avatar_file_id=profile.profile_image_file_id if profile else None,
        status=cast(
            Literal["REGISTERED", "WAITLISTED", "CANCELLED"], registration.status
        ),
        participation_basis=cast(
            Literal["VOLUNTEER", "STAFF"], registration.participation_basis
        ),
        attendance_status=registration.attendance_status,
        attendance_review_required=registration.attendance_review_required,
        registered_at=registration.registered_at,
        waitlisted_at=registration.waitlisted_at,
        cancelled_at=registration.cancelled_at,
        cancellation_reason=registration.cancellation_reason,
        check_in_at=registration.check_in_at,
        check_out_at=registration.check_out_at,
        session_attendance=[
            EventSessionAttendanceRead(
                session_id=row.event_session_id,
                session_date=row.session.session_date,
                session_order=row.session.session_order,
                service_hours=row.session.service_hours,
                attendance_status=row.attendance_status,
                attendance_review_required=row.attendance_review_required,
                check_in_at=row.check_in_at,
                check_out_at=row.check_out_at,
                updated_by_user_id=row.updated_by_user_id,
                review_note=row.review_note,
            )
            for row in sorted(
                registration.session_attendance,
                key=lambda item: item.session.session_order,
            )
        ],
    )


async def participant_avatar_candidates(
    db: AsyncSession, event_id: uuid.UUID, actor: FileActor
):
    if not {"events.read", "registrations.read"}.issubset(actor.permissions):
        return []
    event = await get_event(db, event_id)
    if event is None:
        return []
    try:
        await require_event_visible(
            db,
            event,
            actor.user_id,
            is_admin="events.manage_all" in actor.permissions,
            can_review="events.approve" in actor.permissions,
            read_only=True,
        )
    except HTTPException as exc:
        if exc.status_code != 404:
            raise
        return []

    return (
        await db.execute(
            select(
                EventRegistration.volunteer_user_id, UserProfile.profile_image_file_id
            )
            .select_from(EventRegistration)
            .join(User, User.id == EventRegistration.volunteer_user_id)
            .join(UserProfile, UserProfile.user_id == User.id)
            .join(File, File.id == UserProfile.profile_image_file_id)
            .where(
                EventRegistration.event_id == event_id,
                EventRegistration.status == "REGISTERED",
                User.deleted_at.is_(None),
                User.status == UserStatus.ACTIVE,
                File.uploaded_by_user_id == User.id,
                File.purpose == "USER_AVATAR",
                File.status == FileStatus.READY,
                File.is_temporary.is_(False),
                File.deleted_at.is_(None),
            )
            .order_by(EventRegistration.registered_at, EventRegistration.id)
            .limit(3)
        )
    ).all()


async def require_participant(
    db: AsyncSession, event: Event, user_id: uuid.UUID, settings: Settings
) -> str:
    """Check everything personal about taking a place; return the basis to record."""
    if await access_repo.on_event_team(db, event, user_id):
        raise HTTPException(
            409, "You help run this event, so you can't register as a participant"
        )
    result = await eligibility.calculate(db, settings, user_id)
    if not result.eligible_for_participation or result.participation_basis is None:
        raise HTTPException(
            403,
            {
                "message": "You are not eligible to register for this event yet",
                "blocking_reasons": result.blocking_reasons,
            },
        )
    if result.age is not None and (
        (event.min_age is not None and result.age < event.min_age)
        or (event.max_age is not None and result.age > event.max_age)
    ):
        raise HTTPException(422, "You do not meet this event's age requirements")
    if event.allowed_gender != "ALL":
        profile = await db.get(UserProfile, user_id)
        if not (
            profile and profile.gender and profile.gender.value == event.allowed_gender
        ):
            raise HTTPException(422, "You do not meet this event's gender requirements")
    return result.participation_basis


async def list_event_participants(
    db: AsyncSession,
    event: Event,
    pagination,
    *,
    search: str | None,
    attendance_status: str | None,
    registration_status: str | None,
    session_id: uuid.UUID | None,
):
    if session_id is not None and session_id not in {
        session.id for session in event.sessions
    }:
        raise HTTPException(404, "Event session not found")
    await refresh_completed_attendance(db, event)
    registrations, meta = await event_participants(
        db,
        event.id,
        pagination,
        search=search,
        attendance_status=attendance_status,
        registration_status=registration_status,
        session_id=session_id,
    )
    return [participant_read(row) for row in registrations], meta


def require_other_participants(
    registrations: Iterable[EventRegistration], actor_id: uuid.UUID
) -> None:
    """Attendance credits service hours, so nobody records their own."""
    if any(row.volunteer_user_id == actor_id for row in registrations):
        raise HTTPException(
            403,
            "Someone else must record your own attendance. Leave yourself out and "
            "try again.",
        )


async def read_event_participant(
    db: AsyncSession, event: Event, registration_id: uuid.UUID
) -> EventRegistrationRead:
    await refresh_completed_attendance(db, event)
    registration = await registrations_repo.event_participant(
        db, event.id, registration_id
    )
    if registration is None:
        raise HTTPException(404, "Event participant not found")
    return participant_read(registration)
