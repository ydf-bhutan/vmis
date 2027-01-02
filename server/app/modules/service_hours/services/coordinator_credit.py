import uuid
from datetime import timedelta
from decimal import Decimal

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.events.models import (
    Event,
    EventRegistration,
    EventSession,
    EventSessionAttendance,
)
from app.modules.service_hours.models import (
    CoordinatorServiceContribution,
    ServiceHourRecord,
)
from app.modules.service_hours.services.admin_credit import counts_toward_hours
from app.modules.service_hours.services.creator_credit import (
    completed_creator_events,
    creator_credit_requirements,
    creator_credit_windows,
)
from app.modules.service_hours.services.credit_windows import (
    combined_hours,
    contribution_windows,
    duration,
    merge_windows,
)

Contribution = CoordinatorServiceContribution


def verified_contributions():
    # A creator may also have a separately reviewed contribution for this event.
    return (
        select(Contribution)
        .join(Event, Event.id == Contribution.event_id)
        .where(
            Contribution.status == "VERIFIED",
            counts_toward_hours(Contribution.user_id, Event.start_at),
            or_(
                Contribution.user_id != Event.created_by_user_id,
                and_(*creator_credit_requirements()),
            ),
        )
    )


async def has_coordinator_contributions(db: AsyncSession, user_id: uuid.UUID) -> bool:
    return bool(
        await db.scalar(
            select(
                or_(
                    select(Contribution.id)
                    .join(Event, Event.id == Contribution.event_id)
                    .where(
                        Contribution.user_id == user_id,
                        counts_toward_hours(user_id, Event.start_at),
                    )
                    .exists(),
                    select(Event.id).where(*completed_creator_events(user_id)).exists(),
                )
            )
        )
    )


async def coordinator_totals(
    db: AsyncSession, user_id: uuid.UUID, participation: Decimal
) -> tuple[Decimal, Decimal]:
    records = list(
        await db.scalars(
            verified_contributions().where(Contribution.user_id == user_id)
        )
    )
    windows = [window for record in records for window in contribution_windows(record)]
    for event_windows in (await creator_credit_windows(db, user_id)).values():
        windows.extend(event_windows)
    if not participation:
        hours = duration(merge_windows(windows)).quantize(Decimal("0.01"))
        return hours, hours

    credits = (
        await db.execute(
            select(
                Event.start_at,
                EventRegistration.check_in_at,
                ServiceHourRecord.hours,
                ServiceHourRecord.registration_id,
                ServiceHourRecord.source,
            )
            .select_from(Event)
            .join(EventRegistration, EventRegistration.event_id == Event.id)
            .join(
                ServiceHourRecord,
                ServiceHourRecord.registration_id == EventRegistration.id,
            )
            .where(
                ServiceHourRecord.volunteer_user_id == user_id,
                ServiceHourRecord.status == "VERIFIED",
                counts_toward_hours(user_id, Event.start_at),
            )
        )
    ).all()
    sessions = (
        await db.execute(
            select(
                EventSessionAttendance.registration_id,
                EventSession.start_at,
                EventSession.service_hours,
            )
            .select_from(EventSessionAttendance)
            .join(
                EventSession, EventSession.id == EventSessionAttendance.event_session_id
            )
            .join(
                ServiceHourRecord,
                ServiceHourRecord.registration_id
                == EventSessionAttendance.registration_id,
            )
            .where(
                ServiceHourRecord.volunteer_user_id == user_id,
                ServiceHourRecord.status == "VERIFIED",
                ServiceHourRecord.source == "EVENT_CREDIT",
                EventSessionAttendance.attendance_status == "PRESENT",
            )
        )
    ).all()
    session_totals: dict[uuid.UUID, Decimal] = {}
    for registration_id, _, hours in sessions:
        session_totals[registration_id] = (
            session_totals.get(registration_id, Decimal(0)) + hours
        )
    session_ids = {
        registration_id
        for _, _, hours, registration_id, _ in credits
        if session_totals.get(registration_id) == hours
    }
    credited_windows = [
        (anchor, anchor + timedelta(hours=float(hours)))
        for start, check_in, hours, registration_id, source in credits
        if registration_id not in session_ids
        and (anchor := (check_in if source == "CHECK_IN_OUT" else start) or check_in)
        is not None
    ]
    credited_windows.extend(
        (start, start + timedelta(hours=float(hours)))
        for registration_id, start, hours in sessions
        if registration_id in session_ids
    )
    return duration(merge_windows(windows)).quantize(Decimal("0.01")), combined_hours(
        participation, credited_windows, windows
    ).quantize(Decimal("0.01"))
