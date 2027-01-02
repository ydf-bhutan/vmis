import uuid
from datetime import UTC, datetime
from typing import Literal

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.services.capture import capture
from app.modules.events.models import (
    Event,
    EventRegistration,
    EventSession,
    EventSessionAttendance,
    EventSessionFile,
)
from app.modules.events.repositories import registrations as registrations_repo
from app.modules.events.schemas import (
    EventAttendanceUpdateInput,
    EventRegistrationRead,
    EventSessionAttendanceSummaryRead,
)
from app.modules.events.services.attendance_finalization import (
    refresh_completed_attendance,
)
from app.modules.events.services.attendance_records import (
    sync_session_attendance_summary,
)
from app.modules.events.services.attendance_scans import record_attendance_scan
from app.modules.events.services.event_views import event_read
from app.modules.events.services.participants import (
    participant_read,
    require_other_participants,
)
from app.modules.service_hours.services.service_hours import (
    reconcile_attendance_change,
    sync_session_attendance_hours,
    verify_attendance_hours,
)
from app.modules.users.repositories.users import undeleted_user_exists

MAX_EVENT_SESSION_ATTENDANCE_FILES = 10


async def event_session_attendance_summary(
    db: AsyncSession, event: Event, session_id: uuid.UUID
) -> EventSessionAttendanceSummaryRead:
    if session_id not in {session.id for session in event.sessions}:
        raise HTTPException(404, "Event session not found")
    await refresh_completed_attendance(db, event)
    summary = await registrations_repo.event_session_attendance_summary(
        db, event.id, session_id
    )
    return EventSessionAttendanceSummaryRead.model_validate(summary)


async def remove_event_session_attendance_file(
    db: AsyncSession,
    session_id: uuid.UUID,
    file_id: uuid.UUID,
    event: Event,
    actor_id: uuid.UUID,
) -> None:
    link = await db.scalar(
        select(EventSessionFile)
        .where(
            EventSessionFile.event_session_id == session_id,
            EventSessionFile.file_id == file_id,
        )
        .with_for_update()
    )
    if link is None:
        raise HTTPException(404, "Attendance file not found")
    await db.delete(link)
    await capture(
        db,
        actor_user_id=actor_id,
        action="ATTENDANCE_FILE_REMOVED",
        entity_type="event",
        entity_id=event.id,
        target={"name": event.title},
        changes={"session_id": str(session_id), "file_id": str(file_id)},
    )
    await db.commit()


def volunteer_attendance_review_required(
    event: Event, registration: EventRegistration, now: datetime
) -> bool:
    if registration.attendance_review_required:
        return True
    if (
        event.end_at is None
        or event.end_at > now
        or registration.attendance_review_resolved
    ):
        return False
    if event.sessions:
        return True
    return (
        registration.attendance_status != "ABSENT" and registration.check_out_at is None
    )


async def update_participant_attendance(
    db: AsyncSession,
    event: Event,
    registration_id: uuid.UUID,
    data: EventAttendanceUpdateInput,
    actor_id: uuid.UUID,
) -> EventRegistrationRead:
    if event.published_at is None:
        raise HTTPException(
            409, "Attendance can only be recorded for a published event"
        )
    registration = await db.scalar(
        select(EventRegistration)
        .where(
            EventRegistration.id == registration_id,
            EventRegistration.event_id == event.id,
            EventRegistration.status == "REGISTERED",
            undeleted_user_exists(EventRegistration.volunteer_user_id),
        )
        .with_for_update()
    )
    if registration is None:
        raise HTTPException(404, "Registered participant not found")
    require_other_participants([registration], actor_id)
    effective_status = event_read(event).status
    if effective_status not in {"OPEN", "FULL", "COMPLETED"}:
        raise HTTPException(409, "Attendance is closed for this event")
    if effective_status == "COMPLETED" and data.action not in {"PRESENT", "ABSENT"}:
        raise HTTPException(409, "Choose present or absent after the event ends")
    if event.sessions:
        if data.session_id is None:
            raise HTTPException(422, "Choose the event day to update attendance")
        if data.action not in {"PRESENT", "ABSENT", "NOT_MARKED"}:
            raise HTTPException(422, "Use the session QR codes to record check-in/out")
        session = await db.scalar(
            select(EventSession)
            .where(
                EventSession.id == data.session_id,
                EventSession.event_id == event.id,
            )
            .with_for_update()
        )
        if session is None:
            raise HTTPException(404, "Event session not found")
        now = datetime.now(UTC)
        if data.action in {"PRESENT", "ABSENT"} and now < session.start_at:
            raise HTTPException(409, "This event day has not started yet")
        if data.action == "ABSENT" and now < session.end_at:
            raise HTTPException(
                409, "Mark a volunteer absent after this event day ends"
            )
        attendance = await db.scalar(
            select(EventSessionAttendance)
            .where(
                EventSessionAttendance.event_session_id == session.id,
                EventSessionAttendance.registration_id == registration.id,
            )
            .with_for_update()
        )
        if attendance is None:
            attendance = EventSessionAttendance(
                event_id=session.event_id,
                event_session_id=session.id,
                registration_id=registration.id,
            )
            db.add(attendance)
            await db.flush()
        previous = attendance.attendance_status
        changed = (
            previous != data.action
            or attendance.review_note != data.note
            or attendance.attendance_review_required != (data.action == "NOT_MARKED")
        )
        attendance.attendance_status = data.action
        attendance.attendance_review_required = data.action == "NOT_MARKED"
        attendance.updated_by_user_id = actor_id
        attendance.review_note = data.note
        await sync_session_attendance_hours(db, event, registration, actor_id)
        await sync_session_attendance_summary(db, event, registration, actor_id)
        if changed:
            await capture(
                db,
                actor_user_id=actor_id,
                entity_type="event_registration",
                entity_id=registration.id,
                action="ATTENDANCE_UPDATED",
                changes={
                    "event_id": str(event.id),
                    "session_id": str(data.session_id) if data.session_id else None,
                    "from": previous,
                    "to": data.action,
                },
            )
        return await _save_attendance_result(db, event, registration)
    if data.session_id is not None:
        raise HTTPException(422, "This event has no daily attendance sessions")
    previous = registration.attendance_status
    changed = previous != data.action or registration.attendance_review_required != (
        data.action == "NOT_MARKED"
    )
    if data.action in {"CHECK_IN", "CHECK_OUT"}:
        _, changed = await record_attendance_scan(
            db, event, registration, None, data.action, actor_id
        )
    else:
        await mark_single_day_attendance(db, event, registration, data.action, actor_id)
    if changed:
        await capture(
            db,
            actor_user_id=actor_id,
            entity_type="event_registration",
            entity_id=registration.id,
            action="ATTENDANCE_UPDATED",
            changes={
                "event_id": str(event.id),
                "session_id": str(data.session_id) if data.session_id else None,
                "from": previous,
                "to": registration.attendance_status,
                "type": data.action,
            },
        )
    return await _save_attendance_result(db, event, registration)


async def _save_attendance_result(
    db: AsyncSession, event: Event, registration: EventRegistration
) -> EventRegistrationRead:
    refreshed = await registrations_repo.event_participant(
        db, event.id, registration.id
    )
    if refreshed is None:
        raise HTTPException(404, "Event participant not found")
    result = participant_read(refreshed)
    await db.commit()
    return result


async def mark_single_day_attendance(
    db: AsyncSession,
    event: Event,
    registration: EventRegistration,
    action: str,
    actor_id: uuid.UUID,
) -> None:
    now = datetime.now(UTC)
    if event.start_at is None or now < event.start_at:
        raise HTTPException(409, "This event has not started yet")
    if action == "ABSENT" and (event.end_at is None or now < event.end_at):
        raise HTTPException(409, "Mark a volunteer absent after the event ends")
    if action == "PRESENT":
        await verify_attendance_hours(db, event, registration, actor_id)
    else:
        await reconcile_attendance_change(db, registration, action, actor_id)
    registration.attendance_status = action
    registration.attendance_review_required = action == "NOT_MARKED"
    registration.attendance_review_resolved = (
        not registration.attendance_review_required
    )
    registration.attendance_updated_by_user_id = actor_id


async def bulk_update_participant_attendance(
    db: AsyncSession,
    event: Event,
    registration_ids: list[uuid.UUID],
    action: Literal["PRESENT", "ABSENT"],
    actor_id: uuid.UUID,
    session_id: uuid.UUID | None = None,
) -> list[uuid.UUID]:
    session = None
    if event.sessions:
        if session_id is None:
            raise HTTPException(422, "Choose the event day to update attendance")
        session = await db.scalar(
            select(EventSession)
            .where(
                EventSession.id == session_id,
                EventSession.event_id == event.id,
            )
            .with_for_update()
        )
        if session is None:
            raise HTTPException(404, "Event session not found")
    elif session_id is not None:
        raise HTTPException(422, "This event has no daily attendance sessions")
    if event.published_at is None:
        raise HTTPException(
            409, "Attendance can only be recorded for a published event"
        )
    if len(set(registration_ids)) != len(registration_ids):
        raise HTTPException(422, "Each participant can only be selected once")
    registrations = list(
        (
            await db.scalars(
                select(EventRegistration)
                .where(
                    EventRegistration.event_id == event.id,
                    EventRegistration.id.in_(registration_ids),
                    EventRegistration.status == "REGISTERED",
                    undeleted_user_exists(EventRegistration.volunteer_user_id),
                )
                .order_by(EventRegistration.volunteer_user_id)
                .with_for_update()
            )
        ).all()
    )
    if len(registrations) != len(registration_ids):
        raise HTTPException(
            409,
            "Some selected participants are no longer registered. Refresh the roster and try again.",
        )
    require_other_participants(registrations, actor_id)
    effective_status = event_read(event).status
    if effective_status not in {"OPEN", "FULL", "COMPLETED"}:
        raise HTTPException(409, "Attendance is closed for this event")
    changed_ids: list[str] = []
    if session is not None:
        now = datetime.now(UTC)
        if now < session.start_at:
            raise HTTPException(409, "This event day has not started yet")
        if action == "ABSENT" and now < session.end_at:
            raise HTTPException(
                409, "Mark a volunteer absent after this event day ends"
            )

        attendance_rows = list(
            await db.scalars(
                select(EventSessionAttendance)
                .where(
                    EventSessionAttendance.event_session_id == session.id,
                    EventSessionAttendance.registration_id.in_(registration_ids),
                )
                .with_for_update()
            )
        )
        attendance_by_registration = {
            row.registration_id: row for row in attendance_rows
        }
        for registration in registrations:
            attendance = attendance_by_registration.get(registration.id)
            if attendance is None:
                attendance = EventSessionAttendance(
                    event_id=session.event_id,
                    event_session_id=session.id,
                    registration_id=registration.id,
                )
                db.add(attendance)
            if (
                attendance.attendance_status != action
                or attendance.attendance_review_required
                or attendance.review_note is not None
            ):
                changed_ids.append(str(registration.id))
            attendance.attendance_status = action
            attendance.attendance_review_required = False
            attendance.updated_by_user_id = actor_id
            attendance.review_note = None
            await sync_session_attendance_hours(db, event, registration, actor_id)
            await sync_session_attendance_summary(db, event, registration, actor_id)
    else:
        for registration in registrations:
            if (
                registration.attendance_status != action
                or registration.attendance_review_required
            ):
                changed_ids.append(str(registration.id))
            await mark_single_day_attendance(db, event, registration, action, actor_id)
    if changed_ids:
        await capture(
            db,
            actor_user_id=actor_id,
            action="ATTENDANCE_BULK_UPDATED",
            entity_type="event",
            entity_id=event.id,
            target={"name": event.title},
            changes={
                "status": action,
                "session_id": str(session_id) if session_id else None,
                "count": len(changed_ids),
                "registration_ids": changed_ids,
            },
        )
    await db.commit()
    return registration_ids
