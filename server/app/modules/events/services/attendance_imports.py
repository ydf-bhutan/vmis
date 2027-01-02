import csv
import uuid
import zipfile
from datetime import UTC, datetime
from io import BytesIO, StringIO

from fastapi import HTTPException
from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.services.capture import capture
from app.modules.events.models import (
    Event,
    EventRegistration,
    EventSession,
    EventSessionAttendance,
)
from app.modules.events.services.attendance import mark_single_day_attendance
from app.modules.events.services.attendance_records import (
    sync_session_attendance_summary,
)
from app.modules.events.services.event_views import event_read
from app.modules.events.services.participants import require_other_participants
from app.modules.service_hours.services.service_hours import (
    sync_session_attendance_hours,
)
from app.modules.users.repositories.users import undeleted_user_exists


def parse_event_attendance_import(
    content: bytes, filename: str
) -> list[tuple[uuid.UUID, str, str | None]]:
    """Read a bounded CSV/XLSX attendance sheet; IDs and status are explicit columns."""
    if not content or len(content) > 5 * 1024 * 1024:
        raise HTTPException(413, "Choose an attendance file no larger than 5 MB")
    extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    try:
        if extension == "csv":
            text = content.decode("utf-8-sig")
            reader = csv.DictReader(StringIO(text))
            if not reader.fieldnames:
                raise ValueError
            normalized_headers = {
                str(header or "").strip().casefold(): header
                for header in reader.fieldnames
            }
            registration_header = normalized_headers.get("registration id")
            status_header = normalized_headers.get("attendance status")
            note_header = normalized_headers.get("coordinator note")
            if registration_header is None or status_header is None:
                raise HTTPException(
                    422,
                    "The sheet needs Registration ID and Attendance status columns",
                )
            records = []
            for row in reader:
                records.append(
                    (
                        row.get(registration_header),
                        row.get(status_header),
                        row.get(note_header) if note_header else None,
                    )
                )
                if len(records) > 5000:
                    raise HTTPException(
                        413, "An attendance sheet can contain up to 5,000 rows"
                    )
        elif extension == "xlsx":
            with zipfile.ZipFile(BytesIO(content)) as archive:
                entries = archive.infolist()
                names = {entry.filename for entry in entries}
                if (
                    len(entries) > 100
                    or sum(entry.file_size for entry in entries) > 20 * 1024 * 1024
                    or "[Content_Types].xml" not in names
                    or "xl/workbook.xml" not in names
                    or any(
                        name.lower().startswith("xl/externallinks/") for name in names
                    )
                    or any(name.lower().endswith("vbaproject.bin") for name in names)
                ):
                    raise ValueError
            workbook = load_workbook(BytesIO(content), read_only=True, data_only=True)
            sheet = workbook.active
            if sheet.max_row is not None and sheet.max_row > 5001:
                workbook.close()
                raise HTTPException(
                    413, "An attendance sheet can contain up to 5,000 rows"
                )
            if sheet.max_column is not None and sheet.max_column > 30:
                workbook.close()
                raise HTTPException(422, "The attendance sheet has too many columns")
            iterator = sheet.iter_rows(values_only=True)
            headers = next(iterator, None)
            normalized_header_indexes = {
                str(header or "").strip().casefold(): index
                for index, header in enumerate(headers or ())
            }
            registration_index = normalized_header_indexes.get("registration id")
            status_index = normalized_header_indexes.get("attendance status")
            note_index = normalized_header_indexes.get("coordinator note")
            if registration_index is None or status_index is None:
                raise HTTPException(
                    422,
                    "The sheet needs Registration ID and Attendance status columns",
                )
            records = []
            for row in iterator:
                records.append(
                    (
                        row[registration_index]
                        if registration_index < len(row)
                        else None,
                        row[status_index] if status_index < len(row) else None,
                        row[note_index]
                        if note_index is not None and note_index < len(row)
                        else None,
                    )
                )
                if len(records) > 5000:
                    raise HTTPException(
                        413, "An attendance sheet can contain up to 5,000 rows"
                    )
            workbook.close()
        else:
            raise HTTPException(415, "Choose a CSV or Excel (.xlsx) attendance file")
    except HTTPException:
        raise
    except (
        csv.Error,
        UnicodeDecodeError,
        ValueError,
        TypeError,
        KeyError,
        zipfile.BadZipFile,
        InvalidFileException,
        OSError,
    ):
        raise HTTPException(422, "The attendance file could not be read") from None

    parsed: list[tuple[uuid.UUID, str, str | None]] = []
    seen_ids: set[uuid.UUID] = set()
    for row_number, (raw_id, raw_status, raw_note) in enumerate(records, start=2):
        status = str(raw_status or "").strip().replace(" ", "_").upper()
        if status in {"", "NOT_MARKED"}:
            continue
        try:
            registration_id = uuid.UUID(str(raw_id).strip())
        except (ValueError, TypeError, AttributeError):
            raise HTTPException(
                422, f"Invalid Registration ID on row {row_number}"
            ) from None
        if status not in {"PRESENT", "ABSENT"}:
            raise HTTPException(
                422,
                f"Row {row_number}: Attendance status must be Present or Absent",
            )
        if registration_id in seen_ids:
            raise HTTPException(422, f"Registration ID is repeated on row {row_number}")
        note = str(raw_note or "").strip() or None
        if note and (len(note) < 3 or len(note) > 2000):
            raise HTTPException(
                422,
                f"Row {row_number}: Coordinator note must contain 3 to 2,000 characters",
            )
        seen_ids.add(registration_id)
        parsed.append((registration_id, status, note))
        if len(parsed) > 5000:
            raise HTTPException(413, "An attendance sheet can contain up to 5,000 rows")
    if not parsed:
        raise HTTPException(422, "The attendance sheet has no rows to import")
    return parsed


async def import_event_attendance(
    db: AsyncSession,
    event: Event,
    rows: list[tuple[uuid.UUID, str, str | None]],
    actor_id: uuid.UUID,
    *,
    session_id: uuid.UUID | None,
) -> dict[str, int | uuid.UUID | None]:
    if event.published_at is None:
        raise HTTPException(
            409, "Attendance can only be recorded for a published event"
        )
    session = None
    if event.sessions:
        if session_id is None:
            raise HTTPException(422, "Choose one event day before importing attendance")
        session = await db.scalar(
            select(EventSession)
            .where(EventSession.id == session_id, EventSession.event_id == event.id)
            .with_for_update()
        )
        if session is None:
            raise HTTPException(404, "Event session not found")
    elif session_id is not None:
        raise HTTPException(422, "This event has no daily attendance sessions")

    registration_ids = [registration_id for registration_id, _, _ in rows]
    registrations = list(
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
    )
    if len(registrations) != len(registration_ids):
        raise HTTPException(
            409,
            "A row refers to someone who is no longer registered for this event. Refresh the roster and try again.",
        )
    require_other_participants(registrations, actor_id)
    decisions = {
        registration_id: (action, note) for registration_id, action, note in rows
    }
    status = event_read(event).status
    if status not in {"OPEN", "FULL", "COMPLETED"}:
        raise HTTPException(409, "Attendance is closed for this event")

    changed_ids: list[uuid.UUID] = []
    attendance_by_registration: dict[uuid.UUID, EventSessionAttendance] = {}
    if session is not None:
        now = datetime.now(UTC)
        if now < session.start_at:
            raise HTTPException(409, "This event day has not started yet")
        if any(action == "ABSENT" for _, action, _ in rows) and now < session.end_at:
            raise HTTPException(
                409, "Volunteers can be marked absent after this event day ends"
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
            item.registration_id: item for item in attendance_rows
        }
        for registration in registrations:
            action, note = decisions[registration.id]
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
                or attendance.review_note != note
            ):
                changed_ids.append(registration.id)
            attendance.attendance_status = action
            attendance.attendance_review_required = False
            attendance.updated_by_user_id = actor_id
            attendance.review_note = note
            await sync_session_attendance_hours(db, event, registration, actor_id)
            await sync_session_attendance_summary(db, event, registration, actor_id)
    else:
        for registration in registrations:
            action, _ = decisions[registration.id]
            if (
                registration.attendance_status != action
                or registration.attendance_review_required
            ):
                changed_ids.append(registration.id)
            await mark_single_day_attendance(db, event, registration, action, actor_id)

    if changed_ids:
        present = sum(
            decisions[identifier][0] == "PRESENT" for identifier in changed_ids
        )
        await capture(
            db,
            actor_user_id=actor_id,
            action="ATTENDANCE_IMPORTED",
            entity_type="event",
            entity_id=event.id,
            target={"name": event.title},
            changes={
                "count": len(changed_ids),
                "session_id": str(session_id) if session_id else None,
                "present_count": present,
                "absent_count": len(changed_ids) - present,
                "registration_ids": [str(i) for i in changed_ids],
            },
        )
    await db.commit()
    return {
        "updated_count": len(rows),
        "present_count": sum(action == "PRESENT" for _, action, _ in rows),
        "absent_count": sum(action == "ABSENT" for _, action, _ in rows),
        "session_id": session.id if session else None,
    }
