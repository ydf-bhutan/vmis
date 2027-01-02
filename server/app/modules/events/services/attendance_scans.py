import base64
import json
import re
import uuid
from datetime import UTC, datetime, timedelta
from typing import Literal, cast
from urllib.parse import parse_qs, urlsplit

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.modules.audit.services.capture import capture
from app.modules.events.models import (
    Event,
    EventRegistration,
    EventSession,
    EventSessionAttendance,
)
from app.modules.events.repositories.events import get_event
from app.modules.events.repositories.registrations import user_event_registration
from app.modules.events.schemas import (
    EventAttendanceScanInput,
    EventAttendanceScanRead,
    EventAttendanceStatusRead,
)
from app.modules.events.services.attendance_records import (
    sync_session_attendance_summary,
)
from app.modules.service_hours.services.service_hours import (
    sync_session_attendance_hours,
    verify_attendance_hours,
)


async def get_my_event_attendance_status(
    db: AsyncSession,
    event_id: uuid.UUID,
    session_id: uuid.UUID | None,
    user_id: uuid.UUID,
) -> EventAttendanceStatusRead:
    event = await get_event(db, event_id)
    if event is None or event.published_at is None or event.cancelled_at is not None:
        raise HTTPException(404, "Published event not found")
    registration = await user_event_registration(db, event.id, user_id)
    if registration is None or registration.status != "REGISTERED":
        raise HTTPException(403, "Register for this event to view attendance")

    if event.sessions:
        if session_id is None:
            raise HTTPException(409, "Choose the event day to view attendance")
        event_session = next(
            (item for item in event.sessions if item.id == session_id), None
        )
        if event_session is None:
            raise HTTPException(404, "Event day not found")
        attendance = await db.scalar(
            select(EventSessionAttendance).where(
                EventSessionAttendance.event_session_id == event_session.id,
                EventSessionAttendance.registration_id == registration.id,
            )
        )
        return EventAttendanceStatusRead(
            event_id=event.id,
            event_title=event.title,
            attendance_status=(
                cast(
                    Literal["NOT_MARKED", "PRESENT", "ABSENT"],
                    attendance.attendance_status,
                )
                if attendance
                else "NOT_MARKED"
            ),
            attendance_review_required=bool(
                attendance and attendance.attendance_review_required
            ),
            check_in_at=attendance.check_in_at if attendance else None,
            check_out_at=attendance.check_out_at if attendance else None,
            session_id=event_session.id,
            session_date=event_session.session_date,
        )

    if session_id is not None:
        raise HTTPException(422, "This event does not have separate event days")
    return EventAttendanceStatusRead(
        event_id=event.id,
        event_title=event.title,
        attendance_status=cast(
            Literal["NOT_MARKED", "PRESENT", "ABSENT"], registration.attendance_status
        ),
        attendance_review_required=registration.attendance_review_required,
        check_in_at=registration.check_in_at,
        check_out_at=registration.check_out_at,
    )


async def scan_event_attendance(
    db: AsyncSession, data: EventAttendanceScanInput, user_id: uuid.UUID
) -> EventAttendanceScanRead:
    try:
        raw_payload = data.qr_payload
        if raw_payload.startswith(("https://", "http://")):
            parsed_url = urlsplit(raw_payload)
            expected_origin = urlsplit(get_settings().frontend_url)
            if (
                parsed_url.scheme != expected_origin.scheme
                or parsed_url.netloc != expected_origin.netloc
            ):
                raise ValueError
            route_match = re.fullmatch(
                r"/dashboard/volunteer-events/([0-9a-f-]{36})/?",
                parsed_url.path,
                flags=re.IGNORECASE,
            )
            query = parse_qs(parsed_url.query)
            compact = query.get("a", [None])[0]
            encoded = query.get("attendance", [""])[0]
            if route_match is None or not (compact or encoded):
                raise ValueError
            if compact:
                if (
                    re.fullmatch(r"[A-Za-z0-9_-]{23}|[A-Za-z0-9_-]{44}", compact)
                    is None
                ):
                    raise ValueError
                token_data = base64.urlsafe_b64decode(
                    compact + "=" * ((4 - len(compact) % 4) % 4)
                )
                header = token_data[0]
                if header not in {2, 3, 6, 7} or len(token_data) != (
                    33 if header & 4 else 17
                ):
                    raise ValueError
                compact_payload = {
                    "type": "VMIS_EVENT_ATTENDANCE",
                    "version": 1,
                    "event_id": str(uuid.UUID(bytes=token_data[1:17])),
                    "action": "CHECK_OUT" if header & 1 else "CHECK_IN",
                }
                if header & 4:
                    compact_payload["session_id"] = str(
                        uuid.UUID(bytes=token_data[17:33])
                    )
                raw_payload = json.dumps(compact_payload)
            else:
                raw_payload = base64.urlsafe_b64decode(
                    encoded + "=" * ((4 - len(encoded) % 4) % 4)
                ).decode("utf-8")
        else:
            route_match = None
        payload = json.loads(raw_payload)
        if not isinstance(payload, dict):
            raise TypeError
        event_id = uuid.UUID(payload["event_id"])
        if route_match is not None and route_match.group(1).lower() != str(event_id):
            raise ValueError
        action = payload["action"]
        session_id = (
            uuid.UUID(payload["session_id"]) if payload.get("session_id") else None
        )
        if (
            payload.get("type") != "VMIS_EVENT_ATTENDANCE"
            or payload.get("version") != 1
        ):
            raise ValueError
        if action not in {"CHECK_IN", "CHECK_OUT"}:
            raise ValueError
    except (AttributeError, KeyError, TypeError, ValueError):
        raise HTTPException(422, "Invalid event attendance QR code") from None

    event = await get_event(db, event_id, lock=True)
    if event is None or event.published_at is None or event.cancelled_at is not None:
        raise HTTPException(404, "Published event not found")
    session = None
    if event.sessions:
        if session_id is None:
            raise HTTPException(409, "Use the QR code for this event day")
        session = await db.scalar(
            select(EventSession)
            .where(EventSession.id == session_id, EventSession.event_id == event.id)
            .with_for_update()
        )
        if session is None:
            raise HTTPException(422, "This QR code is not for an event session")
    else:
        if session_id is not None:
            raise HTTPException(422, "This QR code is not for this event")
    registration = await db.scalar(
        select(EventRegistration)
        .where(
            EventRegistration.event_id == event_id,
            EventRegistration.volunteer_user_id == user_id,
            EventRegistration.status == "REGISTERED",
        )
        .with_for_update()
    )
    if registration is None:
        raise HTTPException(403, "Register for this event before scanning attendance")
    attendance, changed = await record_attendance_scan(
        db, event, registration, session, action, user_id, self_scan=True
    )
    if changed:
        await capture(
            db,
            actor_user_id=user_id,
            action="ATTENDANCE_SCANNED",
            entity_type="event_registration",
            entity_id=registration.id,
            changes={
                "type": action,
                "session_id": str(session.id) if session else None,
            },
        )
        await db.commit()
    return EventAttendanceScanRead(
        event_id=event.id,
        event_title=event.title,
        action=action,
        attendance_status=cast(
            Literal["NOT_MARKED", "PRESENT", "ABSENT"], attendance.attendance_status
        ),
        attendance_review_required=attendance.attendance_review_required,
        check_in_at=attendance.check_in_at,
        check_out_at=attendance.check_out_at,
        session_id=session.id if session else None,
        session_date=session.session_date if session else None,
    )


async def record_attendance_scan(
    db: AsyncSession,
    event: Event,
    registration: EventRegistration,
    session: EventSession | None,
    action: str,
    actor_id: uuid.UUID,
    *,
    self_scan: bool = False,
) -> tuple[EventRegistration | EventSessionAttendance, bool]:
    attendance: EventRegistration | EventSessionAttendance | None = registration
    if session is not None:
        attendance = await db.scalar(
            select(EventSessionAttendance)
            .where(
                EventSessionAttendance.event_session_id == session.id,
                EventSessionAttendance.registration_id == registration.id,
            )
            .with_for_update()
        )
    check_in = action == "CHECK_IN"
    if attendance is not None:
        recorded_at = attendance.check_in_at if check_in else attendance.check_out_at
        if recorded_at is not None:
            return attendance, False

    now = datetime.now(UTC)
    schedule = session if session is not None else event
    volunteer_checkout = self_scan and not check_in
    if (
        (
            event.status not in {"OPEN", "FULL"}
            and not (volunteer_checkout and event.status == "COMPLETED")
        )
        or schedule.start_at is None
        or schedule.end_at is None
    ):
        raise HTTPException(409, "Attendance scanning is unavailable for this event")
    opens_at = schedule.start_at
    if self_scan:
        opens_at -= timedelta(minutes=30 if check_in else 60)
    closes_at = schedule.end_at + timedelta(hours=3 if volunteer_checkout else 0)
    if not opens_at <= now <= closes_at:
        raise HTTPException(409, "Outside the attendance scanning window")
    # Completion flags missing check-outs for review. A late scan still needs review.
    pending_checkout = (
        volunteer_checkout
        and now >= schedule.end_at
        and attendance is not None
        and attendance.check_in_at is not None
        and attendance.attendance_status == "NOT_MARKED"
    )
    if attendance is not None and (
        (attendance.attendance_review_required and not pending_checkout)
        or (
            attendance.attendance_status != "NOT_MARKED"
            if session is not None
            else registration.attendance_review_resolved
        )
    ):
        raise HTTPException(409, "A coordinator has already reviewed this attendance")
    if not check_in and (attendance is None or attendance.check_in_at is None):
        raise HTTPException(409, "Record check-in for this day before check-out")
    if attendance is None:
        assert session is not None
        attendance = EventSessionAttendance(
            event_id=session.event_id,
            event_session_id=session.id,
            registration_id=registration.id,
        )
        db.add(attendance)
    if check_in:
        attendance.check_in_at = now
    else:
        attendance.check_out_at = now
        attendance.attendance_review_required = self_scan
        if not self_scan:
            attendance.attendance_status = "PRESENT"
    if session is not None:
        assert isinstance(attendance, EventSessionAttendance)
        attendance.updated_by_user_id = actor_id
        if not check_in and not self_scan:
            await sync_session_attendance_hours(db, event, registration, actor_id)
        await sync_session_attendance_summary(db, event, registration, actor_id)
    else:
        registration.attendance_updated_by_user_id = actor_id
        if not check_in and not self_scan:
            registration.attendance_review_resolved = True
            await verify_attendance_hours(db, event, registration, actor_id)
    return attendance, True
