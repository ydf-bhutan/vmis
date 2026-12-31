import csv
import uuid
from io import BytesIO, StringIO
from typing import Literal

from fastapi import HTTPException
from openpyxl import Workbook
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.events.models import Event, EventSession
from app.modules.events.repositories.registrations import event_participants
from app.modules.events.schemas import EventRegistrationRead
from app.modules.events.services.attendance_finalization import (
    refresh_completed_attendance,
)
from app.modules.events.services.participants import participant_read
from app.modules.events.services.spreadsheets import display_enum, spreadsheet_safe
from app.shared import PaginationParams


async def export_event_participants(
    db: AsyncSession,
    event: Event,
    *,
    file_format: Literal["csv", "xlsx"],
    search: str | None,
    attendance_status: str | None,
    registration_status: str | None,
    session_id: uuid.UUID | None,
) -> bytes:
    """Export every roster row matching the participant list filters."""
    if session_id is not None and session_id not in {
        session.id for session in event.sessions
    }:
        raise HTTPException(404, "Event session not found")
    await refresh_completed_attendance(db, event)

    participants: list[EventRegistrationRead] = []
    page = 1
    while True:
        page_rows, meta = await event_participants(
            db,
            event.id,
            PaginationParams(page=page, page_size=100),
            search=search,
            attendance_status=attendance_status,
            registration_status=registration_status,
            session_id=session_id,
        )
        participants.extend(participant_read(row) for row in page_rows)
        if not meta.has_next:
            break
        page += 1

    sessions = sorted(event.sessions, key=lambda item: item.session_order)
    if session_id is not None:
        sessions = [item for item in sessions if item.id == session_id]
    headers = [
        "Registration ID",
        "Volunteer",
        "Email",
        "Phone",
        "Registration status",
        "Session",
        "Session date",
        "Attendance status",
        "Needs review",
        "Check-in time",
        "Check-out time",
        "Credited volunteer hours",
        "Coordinator note",
    ]
    rows: list[list[str]] = []
    for participant in participants:
        attendance_by_session = {
            item.session_id: item for item in participant.session_attendance
        }
        participant_sessions: list[EventSession | None] = (
            list(sessions) if sessions else [None]
        )
        for session in participant_sessions:
            attendance_item = (
                attendance_by_session.get(session.id) if session is not None else None
            )
            rows.append(
                [
                    str(participant.id),
                    participant.volunteer_name,
                    participant.email,
                    participant.phone or "",
                    display_enum(participant.status),
                    (
                        f"Day {session.session_order + 1}"
                        if session is not None
                        else "Event"
                    ),
                    session.session_date.isoformat() if session is not None else "",
                    display_enum(
                        attendance_item.attendance_status
                        if attendance_item
                        else (
                            participant.attendance_status
                            if session is None
                            else "NOT_MARKED"
                        )
                    )
                    if participant.status == "REGISTERED"
                    else "",
                    "Yes"
                    if (
                        attendance_item.attendance_review_required
                        if attendance_item
                        else participant.attendance_review_required
                        if session is None
                        else False
                    )
                    else "No",
                    attendance_item.check_in_at.isoformat()
                    if attendance_item and attendance_item.check_in_at
                    else participant.check_in_at.isoformat()
                    if session is None and participant.check_in_at
                    else "",
                    attendance_item.check_out_at.isoformat()
                    if attendance_item and attendance_item.check_out_at
                    else participant.check_out_at.isoformat()
                    if session is None and participant.check_out_at
                    else "",
                    str(session.service_hours)
                    if session is not None
                    else str(event.service_hours or ""),
                    attendance_item.review_note
                    if attendance_item and attendance_item.review_note
                    else "",
                ]
            )

    if file_format == "csv":
        output = StringIO(newline="")
        writer = csv.writer(output)
        writer.writerow(headers)
        writer.writerows(
            [
                [
                    f"\t{value}"
                    if value.lstrip().startswith(("=", "+", "-", "@"))
                    else value
                    for value in row
                ]
                for row in rows
            ]
        )
        return ("\ufeff" + output.getvalue()).encode("utf-8")

    workbook = Workbook(write_only=True)
    sheet = workbook.create_sheet("Attendance")
    sheet.append(headers)
    for row in rows:
        sheet.append([spreadsheet_safe(value) for value in row])
    output_bytes = BytesIO()
    workbook.save(output_bytes)
    return output_bytes.getvalue()
