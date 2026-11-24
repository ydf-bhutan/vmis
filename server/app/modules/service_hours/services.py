import uuid
from datetime import UTC, datetime
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.badge_rules.models.recognition_level import RecognitionLevel
from app.modules.badge_rules.models.recognition_rule import RecognitionRule
from app.modules.events.models.event import (
    Event,
    EventRegistration,
    EventSession,
    EventSessionAttendance,
)
from app.modules.files.constants import FileStatus
from app.modules.files.models import File
from app.modules.files.policies.access import FileActor
from app.modules.files.services.files import FileService
from app.modules.service_hours.contributions import coordinator_totals
from app.modules.service_hours.models import (
    ServiceHourAction,
    ServiceHourRecord,
    VolunteerAward,
)
from app.modules.service_hours.schemas import (
    BadgeCelebrationAcknowledgedRead,
    MyServiceHoursRead,
    RecognitionBadgeRead,
    ServiceHourEntryRead,
    ServiceHourJourneyStepRead,
    ServiceHourMilestoneRead,
    ServiceHourRecordRead,
    ServiceHourReviewInput,
)
from app.modules.users.models import User


def record_read(row: ServiceHourRecord | None) -> ServiceHourRecordRead | None:
    return ServiceHourRecordRead.model_validate(row) if row else None


async def _action(
    db: AsyncSession,
    record: ServiceHourRecord,
    *,
    action: str,
    actor_id: uuid.UUID | None,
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


async def submit_from_check_out(
    db: AsyncSession,
    registration: EventRegistration,
    actor_id: uuid.UUID,
) -> ServiceHourRecord:
    event = await db.get(Event, registration.event_id)
    if event is None:
        raise HTTPException(404, "Event not found")
    return await verify_attendance_hours(
        db,
        event,
        registration,
        actor_id,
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
    await _action(db, record, action="VERIFIED", actor_id=actor_id, note=note)
    await db.flush()
    total = await db.scalar(
        select(func.coalesce(func.sum(ServiceHourRecord.hours), 0)).where(
            ServiceHourRecord.volunteer_user_id == registration.volunteer_user_id,
            ServiceHourRecord.status == "VERIFIED",
        )
    )
    await _award_automatic_hour_badges(
        db, registration.volunteer_user_id, Decimal(total or 0), now
    )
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
    if total_hours <= 0:
        if record is None or record.status == "REJECTED":
            return record
        note = "Session attendance was updated; no sessions remain confirmed Present."
        record.status = "REJECTED"
        record.reviewed_by_user_id = actor_id
        record.reviewed_at = now
        record.review_note = note
        await _action(db, record, action="REJECTED", actor_id=actor_id, note=note)
        await db.flush()
        await _award_automatic_hour_badges(
            db,
            registration.volunteer_user_id,
            Decimal(0),
            now,
        )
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
    await _action(db, record, action="VERIFIED", actor_id=actor_id, note=note)
    await db.flush()
    total = await db.scalar(
        select(func.coalesce(func.sum(ServiceHourRecord.hours), 0)).where(
            ServiceHourRecord.volunteer_user_id == registration.volunteer_user_id,
            ServiceHourRecord.status == "VERIFIED",
        )
    )
    await _award_automatic_hour_badges(
        db, registration.volunteer_user_id, Decimal(total or 0), now
    )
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
    if record is None:
        return
    if record.status == "VERIFIED":
        raise HTTPException(
            409,
            "Verified service hours cannot be changed after attendance is confirmed",
        )
    if record.status == "PENDING":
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
            note=record.review_note,
        )


async def read_registration_hours(
    db: AsyncSession, registration_id: uuid.UUID
) -> ServiceHourRecordRead | None:
    record = await db.scalar(
        select(ServiceHourRecord).where(
            ServiceHourRecord.registration_id == registration_id
        )
    )
    return record_read(record)


async def acknowledge_badge_celebration(
    db: AsyncSession, volunteer_user_id: uuid.UUID, award_id: uuid.UUID
) -> BadgeCelebrationAcknowledgedRead:
    award = await db.scalar(
        select(VolunteerAward)
        .where(
            VolunteerAward.id == award_id,
            VolunteerAward.volunteer_user_id == volunteer_user_id,
        )
        .with_for_update()
    )
    if award is None:
        raise HTTPException(404, "Badge award not found")
    if award.celebration_seen_at is None:
        award.celebration_seen_at = datetime.now(UTC)
        await db.commit()
    return BadgeCelebrationAcknowledgedRead(
        award_id=award.id,
        seen_at=award.celebration_seen_at or award.awarded_at,
    )


async def _award_automatic_hour_badges(
    db: AsyncSession,
    volunteer_user_id: uuid.UUID,
    verified_hours: Decimal,
    now: datetime,
) -> bool:
    await db.scalar(
        select(User.id).where(User.id == volunteer_user_id).with_for_update()
    )
    # Recompute after serializing this volunteer's concurrent credits.
    verified_hours = Decimal(
        await db.scalar(
            select(func.coalesce(func.sum(ServiceHourRecord.hours), 0)).where(
                ServiceHourRecord.volunteer_user_id == volunteer_user_id,
                ServiceHourRecord.status == "VERIFIED",
            )
        )
        or 0
    )
    rules = (
        (
            await db.execute(
                select(RecognitionRule)
                .join(RecognitionLevel)
                .where(
                    RecognitionRule.is_active.is_(True),
                    RecognitionLevel.is_active.is_(True),
                    RecognitionRule.measurement_type == "VERIFIED_VOLUNTEER_HOURS",
                    RecognitionRule.eligible_user_type.in_(("VOLUNTEER", "BOTH")),
                    RecognitionRule.award_method == "AUTOMATIC",
                    RecognitionRule.effective_at <= now,
                    (RecognitionRule.expires_at.is_(None))
                    | (RecognitionRule.expires_at > now),
                    RecognitionRule.threshold_value <= verified_hours,
                )
                .with_for_update(of=RecognitionRule)
            )
        )
        .scalars()
        .all()
    )
    if not rules:
        return False
    result = await db.execute(
        insert(VolunteerAward)
        .values(
            [
                {
                    "volunteer_user_id": volunteer_user_id,
                    "recognition_rule_id": rule.id,
                    "verified_hours_at_award": verified_hours,
                    "threshold_at_award": rule.threshold_value,
                    "awarded_at": now,
                }
                for rule in rules
            ]
        )
        .on_conflict_do_nothing(
            index_elements=["volunteer_user_id", "recognition_rule_id"]
        )
        .returning(VolunteerAward.id)
    )
    return result.first() is not None


async def review_service_hours(
    db: AsyncSession,
    event: Event,
    registration_id: uuid.UUID,
    data: ServiceHourReviewInput,
    actor_id: uuid.UUID,
) -> ServiceHourRecordRead:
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
    now = datetime.now(UTC)
    record.status = data.decision
    record.reviewed_by_user_id = actor_id
    record.reviewed_at = now
    record.review_note = data.note
    await _action(
        db,
        record,
        action=data.decision,
        actor_id=actor_id,
        note=data.note,
    )
    if data.decision == "VERIFIED":
        await db.flush()
        total = await db.scalar(
            select(func.coalesce(func.sum(ServiceHourRecord.hours), 0)).where(
                ServiceHourRecord.volunteer_user_id == registration.volunteer_user_id,
                ServiceHourRecord.status == "VERIFIED",
            )
        )
        await _award_automatic_hour_badges(
            db, registration.volunteer_user_id, Decimal(total or 0), now
        )
    await db.commit()
    return record_read(record)  # type: ignore[return-value]


async def _artwork_url(
    files: FileService, actor: FileActor, level: RecognitionLevel
) -> str | None:
    if level.badge_file_id is None:
        return None

    async def authorize(file: File) -> bool:
        return (
            file.id == level.badge_file_id
            and file.purpose == "BADGE_ARTWORK"
            and file.status == FileStatus.READY
            and not file.is_temporary
            and file.deleted_at is None
        )

    try:
        return (
            await files.create_domain_download_url(
                level.badge_file_id, actor=actor, authorize=authorize
            )
        ).download_url
    except HTTPException:
        return None


async def my_service_hours(
    db: AsyncSession,
    volunteer_user_id: uuid.UUID,
    files: FileService,
    file_actor: FileActor,
) -> MyServiceHoursRead:
    verified = await db.scalar(
        select(func.coalesce(func.sum(ServiceHourRecord.hours), 0)).where(
            ServiceHourRecord.volunteer_user_id == volunteer_user_id,
            ServiceHourRecord.status == "VERIFIED",
        )
    )
    verified_value = Decimal(verified or 0)
    now = datetime.now(UTC)
    # Reconcile automatic rules against existing totals in case a rule was
    # added or activated after a volunteer's hours were already verified.
    if await _award_automatic_hour_badges(db, volunteer_user_id, verified_value, now):
        await db.commit()
    else:
        await db.rollback()
    pending = await db.scalar(
        select(func.coalesce(func.sum(ServiceHourRecord.hours), 0)).where(
            ServiceHourRecord.volunteer_user_id == volunteer_user_id,
            ServiceHourRecord.status == "PENDING",
        )
    )
    pending_attendance_rows = (
        await db.execute(
            select(EventRegistration, Event)
            .join(Event, Event.id == EventRegistration.event_id)
            .outerjoin(
                ServiceHourRecord,
                ServiceHourRecord.registration_id == EventRegistration.id,
            )
            .where(
                EventRegistration.volunteer_user_id == volunteer_user_id,
                EventRegistration.status == "REGISTERED",
                EventRegistration.attendance_status.in_(("PRESENT", "NOT_MARKED")),
                EventRegistration.check_in_at.is_not(None),
                EventRegistration.check_out_at.is_(None),
                Event.status.in_(("OPEN", "FULL", "COMPLETED", "ARCHIVED")),
                Event.end_at <= now,
                Event.service_hours.is_not(None),
                ServiceHourRecord.id.is_(None),
            )
        )
    ).all()
    earned_rows = (
        await db.execute(
            select(VolunteerAward, RecognitionRule, RecognitionLevel)
            .join(
                RecognitionRule,
                VolunteerAward.recognition_rule_id == RecognitionRule.id,
            )
            .join(
                RecognitionLevel,
                RecognitionRule.recognition_level_id == RecognitionLevel.id,
            )
            .where(VolunteerAward.volunteer_user_id == volunteer_user_id)
            .order_by(RecognitionLevel.display_order, VolunteerAward.awarded_at)
        )
    ).all()
    badges = [
        RecognitionBadgeRead(
            id=award.id,
            name=level.name,
            description=level.description,
            display_order=level.display_order,
            threshold_hours=award.threshold_at_award,
            awarded_at=award.awarded_at,
            artwork_url=await _artwork_url(files, file_actor, level),
            celebration_pending=award.celebration_seen_at is None,
        )
        for award, _rule, level in earned_rows
    ]
    awarded_rules = {rule.id for _award, rule, _level in earned_rows}
    rule_rows = (
        await db.execute(
            select(RecognitionRule, RecognitionLevel)
            .join(
                RecognitionLevel,
                RecognitionRule.recognition_level_id == RecognitionLevel.id,
            )
            .where(
                RecognitionRule.is_active.is_(True),
                RecognitionLevel.is_active.is_(True),
                RecognitionRule.measurement_type == "VERIFIED_VOLUNTEER_HOURS",
                RecognitionRule.eligible_user_type.in_(("VOLUNTEER", "BOTH")),
                RecognitionRule.effective_at <= now,
                (RecognitionRule.expires_at.is_(None))
                | (RecognitionRule.expires_at > now),
            )
            .order_by(RecognitionRule.threshold_value, RecognitionLevel.display_order)
        )
    ).all()
    journey = []
    for rule, level in rule_rows:
        threshold = Decimal(rule.threshold_value)
        remaining = max(threshold - verified_value, Decimal(0))
        progress = min(
            100,
            int((verified_value / threshold * Decimal(100)).quantize(Decimal(1))),
        )
        journey.append(
            ServiceHourJourneyStepRead(
                id=rule.id,
                name=level.name,
                description=level.description,
                display_order=level.display_order,
                threshold_hours=threshold,
                progress_percent=progress,
                remaining_hours=remaining,
                award_method=rule.award_method,
                artwork_url=await _artwork_url(files, file_actor, level),
                is_earned=rule.id in awarded_rules,
            )
        )
    milestones = [
        ServiceHourMilestoneRead.model_validate(item.model_dump(exclude={"is_earned"}))
        for item in journey
        if not item.is_earned
    ]
    entry_rows = (
        await db.execute(
            select(ServiceHourRecord, Event)
            .join(Event, ServiceHourRecord.event_id == Event.id)
            .where(ServiceHourRecord.volunteer_user_id == volunteer_user_id)
            .order_by(ServiceHourRecord.submitted_at.desc(), ServiceHourRecord.id)
            .limit(50)
        )
    ).all()
    entries = [
        ServiceHourEntryRead(
            event_id=event.id,
            event_title=event.title,
            event_start_at=event.start_at,
            event_end_at=event.end_at,
            hours=record.hours,
            source=record.source,
            status=record.status,
            submitted_at=record.submitted_at,
        )
        for record, event in entry_rows
    ]
    entries.extend(
        ServiceHourEntryRead(
            event_id=event.id,
            event_title=event.title,
            event_start_at=event.start_at,
            event_end_at=event.end_at,
            hours=event.service_hours,
            source="EVENT_CREDIT",
            status="PENDING",
            submitted_at=event.end_at or event.updated_at,
        )
        for _registration, event in pending_attendance_rows
        if event.service_hours is not None
    )
    entries.sort(key=lambda entry: entry.submitted_at, reverse=True)
    coordinator_hours, combined_hours = await coordinator_totals(
        db, volunteer_user_id, verified_value
    )
    return MyServiceHoursRead(
        verified_hours=verified_value,
        coordinator_hours=coordinator_hours,
        combined_hours=combined_hours,
        pending_hours=Decimal(pending or 0)
        + sum(
            (
                event.service_hours
                for _registration, event in pending_attendance_rows
                if event.service_hours is not None
            ),
            Decimal(0),
        ),
        badges=badges,
        milestones=milestones,
        journey=journey,
        entries=entries[:50],
    )
