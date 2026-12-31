import uuid
from datetime import UTC, datetime
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import case, func, literal, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.services.capture import capture
from app.modules.audit.services.snapshots import account_snapshot
from app.modules.badge_rules.models.recognition_level import RecognitionLevel
from app.modules.badge_rules.models.recognition_rule import RecognitionRule
from app.modules.events.models import Event
from app.modules.notifications.schemas.notification import NotificationSend
from app.modules.notifications.services.notifications import NotificationService
from app.modules.service_hours.models import ServiceHourRecord, VolunteerAward
from app.modules.service_hours.schemas.service_hour import (
    BadgeCelebrationAcknowledgedRead,
)
from app.modules.service_hours.services.admin_credit import (
    counts_toward_hours,
    earns_hours,
)
from app.modules.service_hours.services.coordinator_credit import coordinator_totals
from app.modules.users.models import User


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


async def lock_volunteer_credit(db: AsyncSession, volunteer_user_id: uuid.UUID) -> None:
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
            select(func.coalesce(func.sum(ServiceHourRecord.hours), 0))
            .join(Event, Event.id == ServiceHourRecord.event_id)
            .where(
                ServiceHourRecord.volunteer_user_id == user_id,
                ServiceHourRecord.status == "VERIFIED",
                counts_toward_hours(user_id, Event.start_at),
            )
        )
        or 0
    )
    coordinator, combined = await coordinator_totals(db, user_id, volunteer)
    return volunteer, coordinator, combined


def unearned_automatic_hour_rules(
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
    await award_automatic_hour_badges(db, user_id, datetime.now(UTC))


async def award_automatic_hour_badges(
    db: AsyncSession,
    volunteer_user_id: uuid.UUID,
    now: datetime,
) -> bool:
    if not await earns_hours(db, volunteer_user_id):
        return False
    await lock_volunteer_credit(db, volunteer_user_id)
    # Recompute after serializing this user's concurrent credits.
    await db.flush()
    _volunteer, _coordinator, verified_hours = await verified_service_hours(
        db, volunteer_user_id
    )
    # Capture the rule and the badge name in the same statement that awards it.
    eligible = unearned_automatic_hour_rules(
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
