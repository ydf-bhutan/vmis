import base64
import json
import uuid
from datetime import datetime
from typing import Any, cast

from fastapi import HTTPException
from sqlalchemy import func, literal, or_, select, tuple_, update
from sqlalchemy.engine import CursorResult
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import contains_eager

from app.modules.emails.models import EmailJob
from app.modules.notifications.models import NotificationMessage as Message
from app.modules.notifications.models import NotificationPreference, NotificationReceipt
from app.modules.notifications.models import NotificationReceipt as Receipt
from app.modules.notifications.schemas.notification import NotificationRead
from app.modules.onboarding.models import WorkflowEvent
from app.modules.onboarding.services.common import now
from app.modules.users.models import User


async def preferences_by_category(
    user: User,
    db: AsyncSession,
) -> dict[str, NotificationPreference]:
    rows = {
        row.category: row
        for row in await db.scalars(
            select(NotificationPreference).where(
                NotificationPreference.user_id == user.id
            )
        )
    }
    return rows


async def delivery_stats(
    db: AsyncSession,
) -> dict[str, dict[Any, Any] | int | None | datetime]:
    jobs = {
        status: total
        for status, total in await db.execute(
            select(EmailJob.status, func.count()).group_by(EmailJob.status)
        )
    }
    data = {
        "email_jobs": jobs,
        "pending_events": await db.scalar(
            select(func.count())
            .select_from(WorkflowEvent)
            .where(WorkflowEvent.processed_at.is_(None))
        ),
        "oldest_pending_event": await db.scalar(
            select(func.min(WorkflowEvent.created_at)).where(
                WorkflowEvent.processed_at.is_(None)
            )
        ),
        "pending_realtime_signals": await db.scalar(
            select(func.count())
            .select_from(NotificationReceipt)
            .where(
                NotificationReceipt.in_app.is_(True),
                NotificationReceipt.signaled_at.is_(None),
            )
        ),
    }
    return data


def inbox_statement(user_id: uuid.UUID):
    return (
        select(Receipt)
        .join(Receipt.message)
        .options(contains_eager(Receipt.message))
        .where(
            Receipt.user_id == user_id,
            Receipt.in_app.is_(True),
            Receipt.dismissed_at.is_(None),
            or_(Message.expires_at.is_(None), Message.expires_at > now()),
        )
    )


def read(row: Receipt) -> NotificationRead:
    return NotificationRead(
        id=row.id,
        message_id=row.message_id,
        type=row.message.type,
        category=row.message.category,
        title=row.message.title,
        body=row.message.body,
        action_path=row.message.action_path,
        read_at=row.read_at,
        created_at=row.created_at,
    )


async def read_inbox_rows(
    db: AsyncSession, rows: list[Receipt]
) -> list[NotificationRead]:
    # Resolve old event-report destinations without rewriting message fingerprints.
    items = [read(row) for row in rows]
    legacy: dict[int, uuid.UUID] = {}
    for index, row in enumerate(rows):
        message = row.message
        if (
            message.action_path != "/dashboard/reports/documents"
            or message.type
            not in {
                "EVENT_REPORT_WITHDRAW",
                "EVENT_REPORT_RESUBMIT",
                "EVENT_REPORT_REQUEST_CHANGES",
            }
        ):
            continue
        parts = message.idempotency_key.split(":", 3)
        if (
            len(parts) != 4
            or parts[0] != "event-report"
            or message.type != f"EVENT_REPORT_{parts[2].upper()}"
        ):
            continue
        try:
            legacy[index] = uuid.UUID(parts[1])
        except ValueError:
            continue
    if legacy:
        from app.modules.events.models import EventReport

        events = {
            report_id: event_id
            for report_id, event_id in (
                await db.execute(
                    select(EventReport.id, EventReport.event_id).where(
                        EventReport.id.in_(set(legacy.values()))
                    )
                )
            ).all()
        }
        for index, report_id in legacy.items():
            event_id = events.get(report_id)
            items[index].action_path = (
                f"/dashboard/events/{event_id}?tab=report"
                if event_id
                else "/dashboard/events/reports"
            )
    return items


async def list_inbox(
    db: AsyncSession,
    user_id: uuid.UUID,
    limit: int,
    cursor: str | None,
    unread_only: bool,
):
    statement = inbox_statement(user_id)
    if unread_only:
        statement = statement.where(Receipt.read_at.is_(None))
    if cursor:
        try:
            timestamp, identifier = json.loads(
                base64.urlsafe_b64decode(cursor.encode()).decode()
            )
            timestamp = datetime.fromisoformat(timestamp)
            if timestamp.tzinfo is None:
                raise ValueError("Naive cursor")
            statement = statement.where(
                tuple_(Receipt.created_at, Receipt.id)
                < tuple_(literal(timestamp), literal(uuid.UUID(identifier)))
            )
        except (ValueError, TypeError, UnicodeError, json.JSONDecodeError):
            raise HTTPException(422, "Invalid notification cursor") from None
    rows = list(
        await db.scalars(
            statement.order_by(Receipt.created_at.desc(), Receipt.id.desc()).limit(
                limit + 1
            )
        )
    )
    more, rows = len(rows) > limit, rows[:limit]
    next_cursor = (
        base64.urlsafe_b64encode(
            json.dumps([rows[-1].created_at.isoformat(), str(rows[-1].id)]).encode()
        ).decode()
        if more
        else None
    )
    return await read_inbox_rows(db, rows), {
        "next_cursor": next_cursor,
        "has_more": more,
        "limit": limit,
    }


async def unread_count(db: AsyncSession, user_id: uuid.UUID) -> int:
    return (
        await db.scalar(
            select(func.count()).select_from(
                inbox_statement(user_id).where(Receipt.read_at.is_(None)).subquery()
            )
        )
        or 0
    )


async def mark_all_read(
    db: AsyncSession, user_id: uuid.UUID, *, up_to: datetime | None = None
) -> int:
    """Mark the caller's visible unread inbox items read; the caller commits."""
    statement = update(Receipt).where(
        Receipt.user_id == user_id,
        Receipt.in_app.is_(True),
        Receipt.read_at.is_(None),
        Receipt.dismissed_at.is_(None),
    )
    if up_to is not None:
        statement = statement.where(Receipt.created_at <= up_to)
    result = await db.execute(statement.values(read_at=now()))
    return cast(CursorResult, result).rowcount
