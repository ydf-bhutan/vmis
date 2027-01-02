"""What a valid announcement needs."""

import uuid
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import Any

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.announcements.models import Announcement
from app.modules.announcements.repositories import announcements as repo
from app.modules.announcements.services.sanitizer import sanitize_html, visible_text
from app.modules.audit.services.capture import capture


@asynccontextmanager
async def write(db: AsyncSession):
    try:
        yield
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            409, "Announcement data conflicts with an existing record"
        ) from exc
    except BaseException:
        await db.rollback()
        raise


def now() -> datetime:
    return datetime.now(UTC)


async def audit(
    db: AsyncSession,
    actor_id: uuid.UUID | None,
    row: Announcement,
    action: str,
    changes: dict[str, Any],
) -> None:
    """Stage one event. Content, attachment names and audience members stay out."""
    await capture(
        db,
        actor_user_id=actor_id,
        system_name="Announcement publisher" if actor_id is None else None,
        action=action,
        entity_type="announcement",
        entity_id=row.id,
        changes=changes,
    )


def schedule_time(value: datetime | None) -> str | None:
    return value.astimezone(UTC).isoformat() if value else None


def clean_content(value: str) -> str:
    """Sanitized HTML, or an empty string when nothing would be visible."""
    content = sanitize_html(value)
    return content if visible_text(content).strip() else ""


def validate_description(content: str) -> None:
    if not visible_text(content).strip():
        raise HTTPException(422, "Add a description before publishing")


def validate_draft(title: str, content: str) -> None:
    if not title.strip() and not visible_text(content):
        raise HTTPException(
            422, "Enter a title or content before saving an announcement draft"
        )


def pin_fields(data) -> tuple[bool, datetime | None]:
    """The pin to store: an end time only means something while pinned."""
    if not data.is_pinned:
        return False, None
    until = data.pinned_until.astimezone(UTC) if data.pinned_until else None
    if until is not None and until <= now():
        raise HTTPException(422, "Choose a future time for the pin to end")
    return True, until


def pin_active(row: Announcement, at: datetime | None = None) -> bool:
    at = at or now()
    return row.is_pinned and (row.pinned_until is None or row.pinned_until > at)


def validate_publish_title(title: str) -> None:
    if not 3 <= len(title.strip()) <= 200:
        raise HTTPException(422, "Title must contain 3 to 200 characters")


def validate_publish(
    row: Announcement,
    *,
    schedule: datetime | None = None,
    has_audience: bool | None = None,
) -> None:
    validate_publish_title(row.title)
    validate_description(row.content)
    if has_audience is None:
        has_audience = bool(row.roles or row.locations or row.organizations)
    if not row.target_all and not has_audience:
        raise HTTPException(422, "Select at least one target audience")
    if schedule is not None and schedule.astimezone(UTC) <= now():
        raise HTTPException(422, "Scheduled publication time must be in the future")


async def retrieve(db: AsyncSession, identifier: uuid.UUID, *, lock=False):
    row = await repo.get(db, identifier, lock=lock)
    if row is None:
        raise HTTPException(404, "Announcement not found")
    return row
