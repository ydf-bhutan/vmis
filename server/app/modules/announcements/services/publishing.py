"""Publishing, scheduling and archiving announcements."""

import uuid
from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.announcements.models import Announcement
from app.modules.announcements.services.announcement_rules import (
    audit,
    now,
    retrieve,
    schedule_time,
    validate_publish,
    write,
)
from app.modules.files.policies.access import FileActor
from app.modules.files.services.files import FileService


async def publish(service: FileService, actor: FileActor, identifier: uuid.UUID):
    actor.require("announcements.publish")
    async with write(service.db):
        row = await retrieve(service.db, identifier, lock=True)
        if row.status not in {"DRAFT", "SCHEDULED"}:
            raise HTTPException(
                409, "Only draft or scheduled announcements can be published"
            )
        validate_publish(row)
        previous = row.status
        row.status, row.publish_method, row.published_at = "PUBLISHED", "NOW", now()
        row.scheduled_at = None
        row.updated_by_user_id = actor.user_id
        await audit(
            service.db,
            actor.user_id,
            row,
            "announcement_published",
            {"from": previous, "to": row.status},
        )
    return await retrieve(service.db, identifier)


async def schedule(
    service: FileService, actor: FileActor, identifier: uuid.UUID, when: datetime
):
    actor.require("announcements.publish")
    async with write(service.db):
        row = await retrieve(service.db, identifier, lock=True)
        if row.status not in {"DRAFT", "SCHEDULED"}:
            raise HTTPException(
                409, "Only draft or scheduled announcements can be scheduled"
            )
        validate_publish(row, schedule=when)
        previous, previous_time = row.status, row.scheduled_at
        row.status, row.publish_method = "SCHEDULED", "SCHEDULED"
        row.scheduled_at = when.astimezone(UTC)
        row.updated_by_user_id = actor.user_id
        if (previous, previous_time) != (row.status, row.scheduled_at):
            await audit(
                service.db,
                actor.user_id,
                row,
                "announcement_scheduled",
                {
                    "from": previous,
                    "to": row.status,
                    "before": {"scheduled_at": schedule_time(previous_time)},
                    "after": {"scheduled_at": schedule_time(row.scheduled_at)},
                },
            )
    return await retrieve(service.db, identifier)


async def cancel_schedule(
    service: FileService, actor: FileActor, identifier: uuid.UUID
):
    actor.require("announcements.publish")
    async with write(service.db):
        row = await retrieve(service.db, identifier, lock=True)
        if row.status != "SCHEDULED":
            raise HTTPException(409, "Only scheduled announcements can be cancelled")
        previous, previous_time = row.status, row.scheduled_at
        row.status, row.publish_method, row.scheduled_at = "DRAFT", None, None
        row.updated_by_user_id = actor.user_id
        await audit(
            service.db,
            actor.user_id,
            row,
            "announcement_schedule_cancelled",
            {
                "from": previous,
                "to": row.status,
                "before": {"scheduled_at": schedule_time(previous_time)},
            },
        )
    return await retrieve(service.db, identifier)


async def archive(service: FileService, actor: FileActor, identifier: uuid.UUID):
    actor.require("announcements.archive")
    async with write(service.db):
        row = await retrieve(service.db, identifier, lock=True)
        if row.status != "PUBLISHED":
            raise HTTPException(409, "Only published announcements can be archived")
        previous = row.status
        row.status, row.archived_at = "ARCHIVED", now()
        # Archived announcements leave readers' lists, so they cannot stay pinned.
        row.is_pinned, row.pinned_until = False, None
        row.updated_by_user_id = actor.user_id
        await audit(
            service.db,
            actor.user_id,
            row,
            "announcement_archived",
            {"from": previous, "to": row.status},
        )
    return await retrieve(service.db, identifier)


async def publish_due(db: AsyncSession, *, limit: int = 100) -> int:
    published = 0
    async with write(db):
        rows = list(
            (
                await db.scalars(
                    select(Announcement)
                    .where(
                        Announcement.status == "SCHEDULED",
                        Announcement.deleted_at.is_(None),
                        Announcement.scheduled_at <= now(),
                    )
                    .order_by(Announcement.scheduled_at, Announcement.id)
                    .limit(limit)
                    .with_for_update(skip_locked=True)
                )
            ).all()
        )
        stamp = now()
        for row in rows:
            previous = row.status
            row.status, row.published_at = "PUBLISHED", stamp
            await audit(
                db,
                None,
                row,
                "announcement_published",
                {
                    "from": previous,
                    "to": row.status,
                    "scheduled_at": schedule_time(row.scheduled_at),
                },
            )
            published += 1
    return published
