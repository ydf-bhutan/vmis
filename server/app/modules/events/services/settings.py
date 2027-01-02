"""Programme-wide event settings and automatic record finalization.

Finalizing an event (stored as status ``ARCHIVED``) locks its attendance and
service hours. Reports and certificates remain available afterwards.
"""

import uuid
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException
from sqlalchemy import exists, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.services.capture import capture
from app.modules.events.models import Event, EventRegistration, EventSettings
from app.modules.events.schemas.settings import EventSettingsRead, EventSettingsUpdate
from app.modules.onboarding.services.common import mutation
from app.modules.users.repositories.users import undeleted_user_exists

DEFAULT_AUTO_FINALIZE_ENABLED = True
DEFAULT_AUTO_FINALIZE_AFTER_DAYS = 14


def _settings_read(row: EventSettings | None) -> EventSettingsRead:
    if row is None:
        return EventSettingsRead(
            auto_finalize_enabled=DEFAULT_AUTO_FINALIZE_ENABLED,
            auto_finalize_after_days=DEFAULT_AUTO_FINALIZE_AFTER_DAYS,
            minimum_gap_minutes=60,
            admins_earn_service_hours=False,
            version=0,
            updated_at=None,
        )
    return EventSettingsRead(
        auto_finalize_enabled=row.auto_finalize_enabled,
        auto_finalize_after_days=row.auto_finalize_after_days,
        minimum_gap_minutes=row.minimum_gap_minutes,
        admins_earn_service_hours=row.admins_earn_service_hours,
        version=row.version,
        updated_at=row.updated_at,
    )


async def read_event_settings(db: AsyncSession) -> EventSettingsRead:
    return _settings_read(await db.get(EventSettings, 1, populate_existing=True))


async def update_event_settings(
    db: AsyncSession, actor_id: uuid.UUID, data: EventSettingsUpdate
) -> EventSettingsRead:
    async with mutation(db):
        # A singleton row plus an optimistic version protects first saves and
        # concurrent edits alike.
        inserted = await db.scalar(
            insert(EventSettings)
            .values(
                id=1,
                version=1,
                auto_finalize_enabled=DEFAULT_AUTO_FINALIZE_ENABLED,
                auto_finalize_after_days=DEFAULT_AUTO_FINALIZE_AFTER_DAYS,
                updated_by_user_id=actor_id,
            )
            .on_conflict_do_nothing()
            .returning(EventSettings.id)
        )
        row = await db.scalar(
            select(EventSettings)
            .where(EventSettings.id == 1)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if row is None:
            raise HTTPException(409, "Settings changed. Reload and try again.")
        if data.version != (0 if inserted else row.version):
            raise HTTPException(409, "Settings changed. Reload before saving.")
        minimum_gap_minutes = (
            row.minimum_gap_minutes
            if data.minimum_gap_minutes is None
            else data.minimum_gap_minutes
        )
        admins_earn_service_hours = (
            row.admins_earn_service_hours
            if data.admins_earn_service_hours is None
            else data.admins_earn_service_hours
        )
        updated = {
            "auto_finalize_enabled": data.auto_finalize_enabled,
            "auto_finalize_after_days": data.auto_finalize_after_days,
            "minimum_gap_minutes": minimum_gap_minutes,
            "admins_earn_service_hours": admins_earn_service_hours,
        }
        changed = [
            field for field, value in updated.items() if getattr(row, field) != value
        ]
        previous = {field: getattr(row, field) for field in changed}
        row.minimum_gap_minutes = minimum_gap_minutes
        row.admins_earn_service_hours = admins_earn_service_hours
        row.auto_finalize_enabled = data.auto_finalize_enabled
        row.auto_finalize_after_days = data.auto_finalize_after_days
        row.version = 1 if inserted else row.version + 1
        row.updated_at = datetime.now(UTC)
        row.updated_by_user_id = actor_id
        await capture(
            db,
            actor_user_id=actor_id,
            action="UPDATED",
            entity_type="event_settings",
            entity_id=uuid.UUID(int=1),
            changes={
                "before": previous,
                "after": {field: getattr(row, field) for field in changed},
                "version": row.version,
            },
        )
        result = _settings_read(row)
    return result


def unresolved_attendance_reviews():
    """Correlated check for registrations that still need a coordinator decision."""
    return exists().where(
        EventRegistration.event_id == Event.id,
        EventRegistration.status == "REGISTERED",
        undeleted_user_exists(EventRegistration.volunteer_user_id),
        EventRegistration.attendance_review_required.is_(True),
    )


async def mark_finalized(
    db: AsyncSession,
    event: Event,
    actor_id: uuid.UUID | None,
    *,
    after_days: int | None = None,
) -> None:
    """Lock the event's records and audit who did it, in the caller's transaction."""
    previous = event.status
    event.status = "ARCHIVED"
    event.archived_at = datetime.now(UTC)
    changes: dict[str, object] = {
        "from": previous,
        "to": event.status,
        "automatic": actor_id is None,
    }
    if after_days is not None:
        changes["after_days"] = after_days
    await capture(
        db,
        actor_user_id=actor_id,
        action="FINALIZED",
        system_name="VMIS event finalization worker" if actor_id is None else None,
        entity_type="event",
        entity_id=event.id,
        changes=changes,
    )


async def finalize_due_events(db: AsyncSession, *, limit: int = 20) -> int:
    """Finalize a bounded batch of completed events past the waiting period.

    Events with unresolved attendance reviews are skipped, never forced. Run
    after attendance finalization so newly completed events are flagged first.
    """
    settings = await read_event_settings(db)
    if not settings.auto_finalize_enabled:
        return 0
    cutoff = datetime.now(UTC) - timedelta(days=settings.auto_finalize_after_days)
    due = list(
        await db.scalars(
            select(Event)
            .where(
                Event.status == "COMPLETED",
                Event.cancelled_at.is_(None),
                Event.archived_at.is_(None),
                Event.attendance_finalized_at.is_not(None),
                Event.end_at <= cutoff,
                ~unresolved_attendance_reviews(),
            )
            .order_by(Event.end_at, Event.id)
            .limit(limit)
            .with_for_update(skip_locked=True)
        )
    )
    for event in due:
        await mark_finalized(
            db, event, None, after_days=settings.auto_finalize_after_days
        )
    await db.commit()
    return len(due)
