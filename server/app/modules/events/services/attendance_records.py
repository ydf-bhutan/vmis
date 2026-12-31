import uuid

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.events.models import Event, EventRegistration, EventSessionAttendance


def require_records_not_finalized(event: Event) -> None:
    if event.status == "ARCHIVED":
        raise HTTPException(
            409,
            "This event's records are finalized. Attendance can no longer be changed.",
        )


async def sync_session_attendance_summary(
    db: AsyncSession,
    event: Event,
    registration: EventRegistration,
    actor_id: uuid.UUID,
) -> None:
    rows = list(
        await db.scalars(
            select(EventSessionAttendance)
            .where(
                EventSessionAttendance.registration_id == registration.id,
                EventSessionAttendance.event_session_id.in_(
                    [session.id for session in event.sessions]
                ),
            )
            .with_for_update()
        )
    )
    present = any(row.attendance_status == "PRESENT" for row in rows)
    all_resolved = len(rows) == len(event.sessions) and all(
        row.attendance_status in {"PRESENT", "ABSENT"}
        and not row.attendance_review_required
        for row in rows
    )
    registration.attendance_status = (
        "PRESENT" if present else "ABSENT" if all_resolved else "NOT_MARKED"
    )
    registration.attendance_review_required = any(
        row.attendance_review_required for row in rows
    )
    registration.attendance_review_resolved = all_resolved
    registration.check_in_at = min(
        (row.check_in_at for row in rows if row.check_in_at is not None),
        default=None,
    )
    registration.check_out_at = max(
        (row.check_out_at for row in rows if row.check_out_at is not None),
        default=None,
    )
    registration.attendance_updated_by_user_id = actor_id
