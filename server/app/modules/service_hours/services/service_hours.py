import uuid
from datetime import UTC, datetime
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.services.capture import capture
from app.modules.events.models.event import Event
from app.modules.events.models.registration import EventRegistration
from app.modules.events.models.session import EventSession, EventSessionAttendance
from app.modules.onboarding.services.common import mutation
from app.modules.service_hours.models import ServiceHourAction, ServiceHourRecord
from app.modules.service_hours.schemas.service_hour import (
    ServiceHourRecordRead,
    ServiceHourReviewInput,
)
from app.modules.service_hours.services.admin_credit import counts_toward_hours
from app.modules.service_hours.services.badge_awards import (
    award_automatic_hour_badges,
    lock_volunteer_credit,
)


def record_read(row: ServiceHourRecord | None) -> ServiceHourRecordRead | None:
    return ServiceHourRecordRead.model_validate(row) if row else None


def _credit_snapshot(record: ServiceHourRecord | None) -> dict[str, str] | None:
    if record is None:
        return None
    hours = format(record.hours, ".2f")
    return {
        "hours": hours,
        "verified_hours": hours if record.status == "VERIFIED" else "0.00",
        "status": record.status,
        "source": record.source,
    }


async def _action(
    db: AsyncSession,
    record: ServiceHourRecord,
    *,
    action: str,
    actor_id: uuid.UUID,
    before: dict[str, str] | None,
    reason_code: str,
    note: str | None = None,
) -> None:
    db.add(
        ServiceHourAction(
            service_hour_record_id=record.id,
            actor_user_id=actor_id,
            action=action,
            hours=record.hours,
            note=note,
        )
    )
    audit_action = (
        "PARTICIPANT_HOURS_REVOKED"
        if action == "REJECTED" and before and before["status"] == "VERIFIED"
        else f"PARTICIPANT_HOURS_{action}"
    )
    await capture(
        db,
        actor_user_id=actor_id,
        action=audit_action,
        entity_type="service_hour_record",
        entity_id=record.id,
        reason_code=reason_code,
        changes={
            "registration_id": str(record.registration_id),
            "before": before,
            "after": _credit_snapshot(record),
        },
    )


async def verify_attendance_hours(
    db: AsyncSession,
    event: Event,
    registration: EventRegistration,
    actor_id: uuid.UUID,
) -> ServiceHourRecord:
    """Credit the event's configured hours once attendance is confirmed."""
    if event.service_hours is None:
        raise HTTPException(
            409, "Set the event's credited service hours before confirming attendance"
        )
    hours = event.service_hours
    note = "Automatically verified using the event's credited volunteer hours after attendance confirmation."

    record = await db.scalar(
        select(ServiceHourRecord)
        .where(ServiceHourRecord.registration_id == registration.id)
        .with_for_update()
    )
    now = datetime.now(UTC)
    before = _credit_snapshot(record)
    if record is None:
        record = ServiceHourRecord(
            registration_id=registration.id,
            event_id=registration.event_id,
            volunteer_user_id=registration.volunteer_user_id,
            hours=hours,
            source="EVENT_CREDIT",
            status="VERIFIED",
            submitted_by_user_id=actor_id,
            reviewed_by_user_id=actor_id,
            reviewed_at=now,
            review_note=note,
        )
        db.add(record)
        await db.flush()
    elif record.status == "VERIFIED":
        if record.hours != hours:
            raise HTTPException(
                409,
                "Verified service hours cannot be changed after attendance is confirmed",
            )
        return record
    else:
        record.hours = hours
        record.source = "EVENT_CREDIT"
        record.status = "VERIFIED"
        record.submitted_by_user_id = actor_id
        record.submitted_at = now
        record.reviewed_by_user_id = actor_id
        record.reviewed_at = now
        record.review_note = note
    await _action(
        db,
        record,
        action="VERIFIED",
        actor_id=actor_id,
        before=before,
        reason_code="EVENT_CREDIT_FROM_PRESENT_ATTENDANCE",
        note=note,
    )
    await db.flush()
    await award_automatic_hour_badges(db, registration.volunteer_user_id, now)
    return record


async def sync_session_attendance_hours(
    db: AsyncSession,
    event: Event,
    registration: EventRegistration,
    actor_id: uuid.UUID,
) -> ServiceHourRecord | None:
    """Set the event credit to the sum of sessions confirmed Present."""
    total_hours = Decimal(
        await db.scalar(
            select(func.coalesce(func.sum(EventSession.service_hours), 0))
            .join(
                EventSessionAttendance,
                EventSessionAttendance.event_session_id == EventSession.id,
            )
            .where(
                EventSession.event_id == event.id,
                EventSessionAttendance.registration_id == registration.id,
                EventSessionAttendance.attendance_status == "PRESENT",
            )
        )
        or 0
    )
    record = await db.scalar(
        select(ServiceHourRecord)
        .where(ServiceHourRecord.registration_id == registration.id)
        .with_for_update()
    )
    now = datetime.now(UTC)
    before = _credit_snapshot(record)
    if total_hours <= 0:
        if record is None or record.status == "REJECTED":
            return record
        note = "Session attendance was updated; no sessions remain confirmed Present."
        record.status = "REJECTED"
        record.reviewed_by_user_id = actor_id
        record.reviewed_at = now
        record.review_note = note
        await _action(
            db,
            record,
            action="REJECTED",
            actor_id=actor_id,
            before=before,
            reason_code="NO_PRESENT_SESSIONS",
            note=note,
        )
        await db.flush()
        await lock_volunteer_credit(db, registration.volunteer_user_id)
        return record
    if event.service_hours is None or total_hours > event.service_hours:
        raise HTTPException(409, "Session credit exceeds the event's configured hours")
    if (
        record is not None
        and record.status == "VERIFIED"
        and record.hours == total_hours
    ):
        return record
    note = "Verified from the assigned hours for sessions confirmed Present."
    if record is None:
        record = ServiceHourRecord(
            registration_id=registration.id,
            event_id=event.id,
            volunteer_user_id=registration.volunteer_user_id,
            hours=total_hours,
            source="EVENT_CREDIT",
            status="VERIFIED",
            submitted_by_user_id=actor_id,
            reviewed_by_user_id=actor_id,
            reviewed_at=now,
            review_note=note,
        )
        db.add(record)
        await db.flush()
    else:
        record.hours = total_hours
        record.source = "EVENT_CREDIT"
        record.status = "VERIFIED"
        record.submitted_by_user_id = actor_id
        record.submitted_at = now
        record.reviewed_by_user_id = actor_id
        record.reviewed_at = now
        record.review_note = note
    await _action(
        db,
        record,
        action="VERIFIED",
        actor_id=actor_id,
        before=before,
        reason_code="SESSION_CREDIT_RECALCULATED",
        note=note,
    )
    await db.flush()
    await award_automatic_hour_badges(db, registration.volunteer_user_id, now)
    return record


async def reconcile_attendance_change(
    db: AsyncSession,
    registration: EventRegistration,
    action: str,
    actor_id: uuid.UUID,
) -> None:
    if action not in {"ABSENT", "NOT_MARKED"}:
        return
    record = await db.scalar(
        select(ServiceHourRecord)
        .where(ServiceHourRecord.registration_id == registration.id)
        .with_for_update()
    )
    if record is None or record.status == "REJECTED":
        return
    if record.status == "VERIFIED":
        await lock_volunteer_credit(db, registration.volunteer_user_id)
    before = _credit_snapshot(record)
    record.status = "REJECTED"
    record.reviewed_by_user_id = actor_id
    record.reviewed_at = datetime.now(UTC)
    record.review_note = (
        "Attendance was changed to " + action.lower().replace("_", " ") + "."
    )
    await _action(
        db,
        record,
        action="REJECTED",
        actor_id=actor_id,
        before=before,
        reason_code=f"ATTENDANCE_{action}",
        note=record.review_note,
    )


async def read_registration_hours(
    db: AsyncSession, registration_id: uuid.UUID
) -> ServiceHourRecordRead | None:
    row = (
        await db.execute(
            select(
                ServiceHourRecord,
                counts_toward_hours(
                    ServiceHourRecord.volunteer_user_id, Event.start_at
                ),
            )
            .join(Event, Event.id == ServiceHourRecord.event_id)
            .where(ServiceHourRecord.registration_id == registration_id)
        )
    ).one_or_none()
    if row is None:
        return None
    record, counted = row
    return ServiceHourRecordRead.model_validate(record).model_copy(
        update={"counts_toward_total": counted}
    )


async def review_service_hours(
    db: AsyncSession,
    event: Event,
    registration_id: uuid.UUID,
    data: ServiceHourReviewInput,
    actor_id: uuid.UUID,
) -> ServiceHourRecordRead:
    if event.published_at is None or event.cancelled_at is not None:
        raise HTTPException(
            409, "Service hours can only be reviewed for completed events"
        )
    if event.status == "ARCHIVED":
        raise HTTPException(
            409,
            "This event's records are finalized. Service hours can no longer be changed.",
        )
    if event.sessions:
        raise HTTPException(
            409, "Correct daily attendance to update this event's hours"
        )
    registration = await db.scalar(
        select(EventRegistration)
        .where(
            EventRegistration.id == registration_id,
            EventRegistration.event_id == event.id,
            EventRegistration.status == "REGISTERED",
        )
        .with_for_update()
    )
    if registration is None:
        raise HTTPException(404, "Registered participant not found")
    if registration.volunteer_user_id == actor_id:
        raise HTTPException(403, "Someone else must review your own service hours")
    if registration.attendance_status != "PRESENT":
        raise HTTPException(409, "Only Present attendance can be verified for hours")
    if event.end_at is None or event.end_at > datetime.now(UTC):
        raise HTTPException(409, "Service hours can be reviewed after the event ends")
    record = await db.scalar(
        select(ServiceHourRecord)
        .where(ServiceHourRecord.registration_id == registration.id)
        .with_for_update()
    )
    if record is None:
        raise HTTPException(404, "No submitted service hours were found")
    if record.status != "PENDING":
        raise HTTPException(409, "Only pending service hours can be reviewed")
    async with mutation(db):
        now = datetime.now(UTC)
        before = _credit_snapshot(record)
        record.status = data.decision
        record.reviewed_by_user_id = actor_id
        record.reviewed_at = now
        record.review_note = data.note
        await _action(
            db,
            record,
            action=data.decision,
            actor_id=actor_id,
            before=before,
            reason_code="MANUAL_HOURS_REVIEW",
            note=data.note,
        )
        if data.decision == "VERIFIED":
            await db.flush()
            await award_automatic_hour_badges(db, registration.volunteer_user_id, now)
    return record_read(record)  # type: ignore[return-value]
