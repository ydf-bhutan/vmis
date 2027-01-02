import uuid
from collections.abc import Sequence
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from fastapi import HTTPException
from sqlalchemy import func, or_, select, union_all
from sqlalchemy.engine import Row
from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.object_storage.exceptions import ObjectStorageError
from app.modules.badge_rules.models.recognition_level import RecognitionLevel
from app.modules.badge_rules.models.recognition_rule import RecognitionRule
from app.modules.events.models.certificate import EventCertificate
from app.modules.events.models.event import Event
from app.modules.events.models.registration import EventRegistration
from app.modules.events.models.session import EventSession, EventSessionAttendance
from app.modules.files.constants import FileStatus
from app.modules.files.models import File
from app.modules.files.policies.access import FileActor
from app.modules.files.services.files import FileService
from app.modules.service_hours.models import ServiceHourRecord, VolunteerAward
from app.modules.service_hours.schemas.service_hour import (
    MyServiceHoursRead,
    RecognitionBadgeRead,
    ServiceHourEntryRead,
    ServiceHourJourneyStepRead,
    ServiceHourMilestoneRead,
)
from app.modules.service_hours.services.admin_credit import counts_toward_hours
from app.modules.service_hours.services.badge_awards import (
    award_automatic_hour_badges,
    unearned_automatic_hour_rules,
)
from app.modules.service_hours.services.coordinator_credit import coordinator_totals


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


async def load_pending_attendance(
    db: AsyncSession,
    volunteer_user_id: uuid.UUID,
    now: datetime,
) -> tuple[Sequence[Row[Any]], Any | Decimal]:
    attendance = EventSessionAttendance
    registered = (
        EventRegistration.volunteer_user_id == volunteer_user_id,
        EventRegistration.status == "REGISTERED",
        Event.published_at.is_not(None),
        Event.cancelled_at.is_(None),
        counts_toward_hours(volunteer_user_id, Event.start_at),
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
    return pending_attendance_rows, pending_attendance_hours


async def load_earned_awards(
    db: AsyncSession,
    volunteer_user_id: uuid.UUID,
    combined_hours: Decimal,
) -> Sequence[Row[tuple[VolunteerAward, RecognitionRule, RecognitionLevel, uuid.UUID]]]:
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
            .where(
                VolunteerAward.volunteer_user_id == volunteer_user_id,
                # A badge the remaining hours still reach stays earned.
                or_(
                    counts_toward_hours(volunteer_user_id, VolunteerAward.awarded_at),
                    VolunteerAward.threshold_at_award <= combined_hours,
                ),
            )
            .order_by(RecognitionLevel.display_order, VolunteerAward.awarded_at)
        )
    ).all()
    return earned_rows


async def load_active_rules(
    db: AsyncSession,
    now: datetime,
) -> Sequence[Row[tuple[RecognitionRule, RecognitionLevel]]]:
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
    return rule_rows


async def build_journey(
    files: FileService,
    file_actor: FileActor,
    awarded_rules: set[uuid.UUID],
    combined_hours: Decimal,
    earned_rows: Sequence[Any],
    rule_rows: Sequence[Any],
) -> list[ServiceHourJourneyStepRead]:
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
    return journey


async def build_entries(
    db: AsyncSession,
    volunteer_user_id: uuid.UUID,
    pending_attendance_rows: Sequence[Any],
) -> list[ServiceHourEntryRead]:
    entry_rows = (
        await db.execute(
            select(ServiceHourRecord, Event)
            .join(Event, ServiceHourRecord.event_id == Event.id)
            .where(
                ServiceHourRecord.volunteer_user_id == volunteer_user_id,
                counts_toward_hours(volunteer_user_id, Event.start_at),
            )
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
    return entries


async def my_service_hours(
    db: AsyncSession,
    volunteer_user_id: uuid.UUID,
    files: FileService,
    file_actor: FileActor,
) -> MyServiceHoursRead:
    verified, pending, can_earn = (
        await db.execute(
            select(
                func.sum(ServiceHourRecord.hours).filter(
                    ServiceHourRecord.status == "VERIFIED"
                ),
                func.sum(ServiceHourRecord.hours).filter(
                    ServiceHourRecord.status == "PENDING"
                ),
                counts_toward_hours(volunteer_user_id, func.now()),
            )
            .join(Event, Event.id == ServiceHourRecord.event_id)
            .where(
                ServiceHourRecord.volunteer_user_id == volunteer_user_id,
                counts_toward_hours(volunteer_user_id, Event.start_at),
            )
        )
    ).one()
    verified_value = Decimal(verified or 0)
    coordinator_hours, combined_hours = await coordinator_totals(
        db, volunteer_user_id, verified_value
    )
    now = datetime.now(UTC)
    # Reconcile new rules and newly eligible creator hours. Ordinary reads
    # with no new eligible rule do not lock the user or write any records.
    if can_earn and await db.scalar(
        unearned_automatic_hour_rules(volunteer_user_id, combined_hours, now)
        .exists()
        .select()
    ):
        if await award_automatic_hour_badges(db, volunteer_user_id, now):
            await db.commit()
        else:
            await db.rollback()

    pending_attendance_rows, pending_attendance_hours = await load_pending_attendance(
        db, volunteer_user_id, now
    )
    earned_rows = await load_earned_awards(db, volunteer_user_id, combined_hours)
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
    # Someone who cannot earn keeps earlier badges but has none to work toward.
    rule_rows = await load_active_rules(db, now) if can_earn else []
    journey = await build_journey(
        files, file_actor, awarded_rules, combined_hours, earned_rows, rule_rows
    )
    milestones = [
        ServiceHourMilestoneRead.model_validate(item.model_dump(exclude={"is_earned"}))
        for item in journey
        if not item.is_earned
    ]
    entries = await build_entries(db, volunteer_user_id, pending_attendance_rows)
    return MyServiceHoursRead(
        can_earn=can_earn,
        verified_hours=verified_value,
        coordinator_hours=coordinator_hours,
        combined_hours=combined_hours,
        pending_hours=Decimal(pending or 0) + pending_attendance_hours,
        badges=badges,
        milestones=milestones,
        journey=journey,
        entries=entries[:50],
    )
