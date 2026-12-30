import uuid
from datetime import UTC, datetime
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import case, func, literal, select, union_all
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.object_storage.exceptions import ObjectStorageError
from app.modules.audit.capture import account_snapshot, capture
from app.modules.badge_rules.models.recognition_level import RecognitionLevel
from app.modules.badge_rules.models.recognition_rule import RecognitionRule
from app.modules.events.models.certificate import EventCertificate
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
from app.modules.notifications.schemas import NotificationSend
from app.modules.notifications.services.notifications import NotificationService
from app.modules.onboarding.services.common import mutation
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
    await _award_automatic_hour_badges(db, registration.volunteer_user_id, now)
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
        await _lock_volunteer_credit(db, registration.volunteer_user_id)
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
    await _award_automatic_hour_badges(db, registration.volunteer_user_id, now)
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
        await _lock_volunteer_credit(db, registration.volunteer_user_id)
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


async def _lock_volunteer_credit(
    db: AsyncSession, volunteer_user_id: uuid.UUID
) -> None:
    # NO KEY UPDATE serializes credits while allowing the foreign-key checks
    # from attendance, the credit ledger, and awards to take KEY SHARE locks.
    await db.scalar(
        select(User.id)
        .where(User.id == volunteer_user_id)
        .with_for_update(key_share=True)
    )


async def verified_service_hours(
    db: AsyncSession, user_id: uuid.UUID
) -> tuple[Decimal, Decimal, Decimal]:
    """Verified volunteer, coordinator and combined service hours.

    Badges use the combined total: volunteer participation plus coordinator
    contributions, with overlapping time counted once.
    """
    volunteer = Decimal(
        await db.scalar(
            select(func.coalesce(func.sum(ServiceHourRecord.hours), 0)).where(
                ServiceHourRecord.volunteer_user_id == user_id,
                ServiceHourRecord.status == "VERIFIED",
            )
        )
        or 0
    )
    coordinator, combined = await coordinator_totals(db, user_id, volunteer)
    return volunteer, coordinator, combined


def _unearned_automatic_hour_rules(
    volunteer_user_id: uuid.UUID, verified_hours: Decimal, now: datetime
):
    return (
        select(RecognitionRule)
        .join(RecognitionLevel)
        .where(
            RecognitionRule.is_active.is_(True),
            RecognitionLevel.is_active.is_(True),
            RecognitionRule.measurement_type == "VERIFIED_VOLUNTEER_HOURS",
            RecognitionRule.award_method == "AUTOMATIC",
            RecognitionRule.effective_at <= now,
            (RecognitionRule.expires_at.is_(None)) | (RecognitionRule.expires_at > now),
            RecognitionRule.threshold_value <= verified_hours,
            ~select(VolunteerAward.id)
            .where(
                VolunteerAward.volunteer_user_id == volunteer_user_id,
                VolunteerAward.recognition_rule_id == RecognitionRule.id,
            )
            .exists(),
        )
    )


async def award_service_hour_badges(db: AsyncSession, user_id: uuid.UUID) -> None:
    """Award newly reached hour badges inside the caller's transaction."""
    await _award_automatic_hour_badges(db, user_id, datetime.now(UTC))


async def _award_automatic_hour_badges(
    db: AsyncSession,
    volunteer_user_id: uuid.UUID,
    now: datetime,
) -> bool:
    await _lock_volunteer_credit(db, volunteer_user_id)
    # Recompute after serializing this user's concurrent credits.
    await db.flush()
    _volunteer, _coordinator, verified_hours = await verified_service_hours(
        db, volunteer_user_id
    )
    # Capture the rule and the badge name in the same statement that awards it.
    eligible = _unearned_automatic_hour_rules(
        volunteer_user_id, verified_hours, now
    ).with_only_columns(
        func.gen_random_uuid(),
        literal(volunteer_user_id),
        RecognitionRule.id,
        literal(verified_hours),
        RecognitionRule.threshold_value,
        literal(now),
        case((RecognitionRule.award_certificate_when_earned, RecognitionLevel.name)),
        case((RecognitionRule.award_certificate_when_earned, literal(now))),
    )
    result = await db.execute(
        insert(VolunteerAward)
        .from_select(
            [
                "id",
                "volunteer_user_id",
                "recognition_rule_id",
                "verified_hours_at_award",
                "threshold_at_award",
                "awarded_at",
                "certificate_badge_name",
                "certificate_retry_at",
            ],
            eligible,
            include_defaults=False,
        )
        .on_conflict_do_nothing(
            index_elements=["volunteer_user_id", "recognition_rule_id"]
        )
        .returning(VolunteerAward.id, VolunteerAward.recognition_rule_id)
    )
    awards = result.all()
    if not awards:
        return False
    badges = {
        rule_id: (name, threshold)
        for rule_id, name, threshold in await db.execute(
            select(
                RecognitionRule.id,
                RecognitionLevel.name,
                RecognitionRule.threshold_value,
            )
            .join(RecognitionLevel)
            .where(RecognitionRule.id.in_([rule_id for _, rule_id in awards]))
        )
    }
    recipient = (await account_snapshot(db, volunteer_user_id)).get("name")
    for award_id, rule_id in awards:
        badge, threshold = badges[rule_id]
        await capture(
            db,
            actor_user_id=None,
            system_name="Badge awards",
            action="BADGE_AWARDED",
            entity_type="volunteer_award",
            entity_id=award_id,
            target={
                "name": " · ".join(filter(None, [badge, recipient])),
                "volunteer_user_id": str(volunteer_user_id),
            },
            changes={
                "verified_hours": float(verified_hours),
                "threshold_value": float(threshold),
            },
        )
        await NotificationService(db).send(
            NotificationSend(
                type="BADGE_EARNED",
                category="RECOGNITION",
                title="You earned a badge",
                body=f'You earned the "{badge}" badge for your verified service hours.',
                recipient_ids=[volunteer_user_id],
                channels=["IN_APP"],
                action_path="/dashboard/volunteer-progress",
                idempotency_key=f"badge-earned:{award_id}",
            )
        )
    return True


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
            await _award_automatic_hour_badges(db, registration.volunteer_user_id, now)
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
    except (HTTPException, ObjectStorageError, ValueError):
        # Unavailable artwork falls back to the default badge.
        return None


async def my_service_hours(
    db: AsyncSession,
    volunteer_user_id: uuid.UUID,
    files: FileService,
    file_actor: FileActor,
) -> MyServiceHoursRead:
    verified, pending = (
        await db.execute(
            select(
                func.sum(ServiceHourRecord.hours).filter(
                    ServiceHourRecord.status == "VERIFIED"
                ),
                func.sum(ServiceHourRecord.hours).filter(
                    ServiceHourRecord.status == "PENDING"
                ),
            ).where(ServiceHourRecord.volunteer_user_id == volunteer_user_id)
        )
    ).one()
    verified_value = Decimal(verified or 0)
    coordinator_hours, combined_hours = await coordinator_totals(
        db, volunteer_user_id, verified_value
    )
    now = datetime.now(UTC)
    # Reconcile new rules and newly eligible creator hours. Ordinary reads
    # with no new eligible rule do not lock the user or write any records.
    if await db.scalar(
        _unearned_automatic_hour_rules(volunteer_user_id, combined_hours, now)
        .exists()
        .select()
    ):
        if await _award_automatic_hour_badges(db, volunteer_user_id, now):
            await db.commit()
        else:
            await db.rollback()

    attendance = EventSessionAttendance
    registered = (
        EventRegistration.volunteer_user_id == volunteer_user_id,
        EventRegistration.status == "REGISTERED",
        Event.published_at.is_not(None),
        Event.cancelled_at.is_(None),
    )
    single_day_pending = (
        select(Event.id.label("event_id"), Event.service_hours.label("hours"))
        .join(EventRegistration, EventRegistration.event_id == Event.id)
        .where(
            *registered,
            ~Event.sessions.any(),
            Event.end_at <= now,
            Event.service_hours.is_not(None),
            EventRegistration.attendance_review_resolved.is_(False),
            EventRegistration.attendance_status != "ABSENT",
            EventRegistration.check_in_at.is_not(None),
            EventRegistration.check_out_at.is_(None),
        )
    )
    daily_pending = (
        select(
            Event.id.label("event_id"),
            func.sum(EventSession.service_hours).label("hours"),
        )
        .join(EventRegistration, EventRegistration.event_id == Event.id)
        .join(attendance, attendance.registration_id == EventRegistration.id)
        .join(EventSession, EventSession.id == attendance.event_session_id)
        .where(
            *registered,
            EventSession.end_at <= now,
            attendance.attendance_status == "NOT_MARKED",
            attendance.check_in_at.is_not(None),
            attendance.check_out_at.is_(None),
        )
        .group_by(Event.id)
    )
    pending_attendance = union_all(single_day_pending, daily_pending).subquery()
    pending_attendance_query = (
        select(
            Event,
            pending_attendance.c.hours,
            func.sum(pending_attendance.c.hours).over(),
        )
        .join(pending_attendance, pending_attendance.c.event_id == Event.id)
        .where(
            ~select(ServiceHourRecord.id)
            .where(
                ServiceHourRecord.event_id == Event.id,
                ServiceHourRecord.volunteer_user_id == volunteer_user_id,
                ServiceHourRecord.status == "PENDING",
            )
            .exists()
        )
        .order_by(Event.end_at.desc(), Event.id)
        .limit(50)
    )
    pending_attendance_rows = (await db.execute(pending_attendance_query)).all()
    pending_attendance_hours = (
        pending_attendance_rows[0][2] if pending_attendance_rows else Decimal(0)
    )
    earned_rows = (
        await db.execute(
            select(
                VolunteerAward, RecognitionRule, RecognitionLevel, EventCertificate.id
            )
            .join(
                RecognitionRule,
                VolunteerAward.recognition_rule_id == RecognitionRule.id,
            )
            .join(
                RecognitionLevel,
                RecognitionRule.recognition_level_id == RecognitionLevel.id,
            )
            .outerjoin(
                EventCertificate,
                (EventCertificate.badge_award_id == VolunteerAward.id)
                & (EventCertificate.status == "ISSUED"),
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
            certificate_status=(
                "ISSUED"
                if certificate_id
                else "ISSUING"
                if award.certificate_retry_at
                else None
            ),
            certificate_badge_name=award.certificate_badge_name,
        )
        for award, _rule, level, certificate_id in earned_rows
    ]
    awarded_rules = {rule.id for _award, rule, _level, _certificate_id in earned_rows}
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
        remaining = max(threshold - combined_hours, Decimal(0))
        progress = min(
            100,
            int(combined_hours / threshold * Decimal(100)),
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
    # A badge stays earned after its rule is deactivated, expires or is
    # replaced. Keep it on the journey unless an active rule already shows the
    # same level.
    shown_levels = {level.id for _rule, level in rule_rows}
    for award, rule, level, _certificate_id in earned_rows:
        if level.id in shown_levels:
            continue
        shown_levels.add(level.id)
        journey.append(
            ServiceHourJourneyStepRead(
                id=rule.id,
                name=level.name,
                description=level.description,
                display_order=level.display_order,
                threshold_hours=Decimal(award.threshold_at_award),
                progress_percent=100,
                remaining_hours=Decimal(0),
                award_method=rule.award_method,
                artwork_url=await _artwork_url(files, file_actor, level),
                is_earned=True,
            )
        )
    journey.sort(key=lambda step: (step.threshold_hours, step.display_order))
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
            hours=hours,
            source="EVENT_CREDIT",
            status="PENDING",
            submitted_at=event.end_at or event.updated_at,
        )
        for event, hours, _total in pending_attendance_rows
    )
    entries.sort(key=lambda entry: entry.submitted_at, reverse=True)
    return MyServiceHoursRead(
        verified_hours=verified_value,
        coordinator_hours=coordinator_hours,
        combined_hours=combined_hours,
        pending_hours=Decimal(pending or 0) + pending_attendance_hours,
        badges=badges,
        milestones=milestones,
        journey=journey,
        entries=entries[:50],
    )
