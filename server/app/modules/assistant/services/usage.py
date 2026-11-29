"""Durable Vimo operation admission and Bhutan calendar boundaries."""

import hashlib
import hmac
import json
import logging
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from anyio import CancelScope
from fastapi import HTTPException
from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.db.session import get_session_factory
from app.modules.assistant.models import (
    AssistantDailyUsage,
    AssistantOperation,
    AssistantSettings,
)

BHUTAN = ZoneInfo("Asia/Thimphu")
logger = logging.getLogger("uvicorn.error")


def periods(now: datetime) -> tuple[date, datetime, date, datetime]:
    day = now.astimezone(BHUTAN).date()
    month = day.replace(day=1)
    next_month = (month + timedelta(days=32)).replace(day=1)
    return (
        day,
        datetime.combine(day + timedelta(days=1), time.min, BHUTAN),
        month,
        datetime.combine(next_month, time.min, BHUTAN),
    )


async def database_now(db: AsyncSession) -> datetime:
    value = await db.scalar(select(func.clock_timestamp()))
    assert isinstance(value, datetime)
    return value


async def limit_settings(db: AsyncSession) -> AssistantSettings | None:
    # This lock orders admission against administrator changes until commit.
    return await db.get(
        AssistantSettings, 1, with_for_update={"read": True}, populate_existing=True
    )


def limit_error(code: str, message: str, resets_at: datetime) -> HTTPException:
    return HTTPException(
        429, {"code": code, "message": message, "resets_at": resets_at.isoformat()}
    )


async def daily_usage(db: AsyncSession, user_id: uuid.UUID, day: date) -> int:
    value = await db.get(AssistantDailyUsage, (user_id, day))
    return value.requests if value else 0


async def accept_operation(
    db: AsyncSession,
    settings: Settings,
    user_id: uuid.UUID,
    operation: str,
    request_id: uuid.UUID | None,
    payload: dict,
) -> tuple[uuid.UUID, str, uuid.UUID] | None:
    row = await limit_settings(db)
    limit = row.daily_request_limit if row else None
    if request_id is None:
        if limit is not None:
            raise HTTPException(
                422, "A request ID is required for this Vimo operation."
            )
        return None
    key = (user_id, operation, request_id)
    fingerprint = hmac.new(
        settings.jwt_secret_key.encode(),
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode(),
        hashlib.sha256,
    ).hexdigest()
    now = await database_now(db)
    inserted = await db.scalar(
        insert(AssistantOperation)
        .values(
            user_id=user_id,
            operation=operation,
            request_id=request_id,
            fingerprint=fingerprint,
            accepted_at=now,
            finished=False,
        )
        .on_conflict_do_nothing()
        .returning(AssistantOperation.request_id)
    )
    if inserted is None:
        existing = await db.get(AssistantOperation, key)
        assert existing is not None
        if not hmac.compare_digest(existing.fingerprint, fingerprint):
            code = "vimo_request_conflict"
            message = "This Vimo request ID was already used with different input."
        elif existing.finished or now - existing.accepted_at >= timedelta(minutes=4):
            code = "vimo_request_finished"
            message = (
                "This message was already received. Reopen the conversation to see its status."
                if operation == "chat"
                else "This Vimo request already ended. Start a new request to try again."
            )
        else:
            code = "vimo_request_in_progress"
            message = "This Vimo request is already in progress."
        raise HTTPException(409, {"code": code, "message": message})

    day, resets_at, _, _ = periods(now)
    counter = AssistantDailyUsage
    statement = (
        insert(counter)
        .values(user_id=user_id, day=day, requests=1)
        .on_conflict_do_update(
            index_elements=[counter.user_id, counter.day],
            set_={"requests": counter.requests + 1},
            where=counter.requests < limit if limit is not None else None,
        )
        .returning(counter.requests)
    )
    if await db.scalar(statement) is None:
        logger.info("vimo_daily_quota_exhausted operation=%s", operation)
        raise limit_error(
            "vimo_daily_quota",
            "You’ve reached today’s Vimo limit. It resets at midnight Bhutan time.",
            resets_at,
        )
    return key


async def finish_operation(key: tuple[uuid.UUID, str, uuid.UUID], factory=None) -> None:
    with CancelScope(shield=True):
        try:
            async with (factory or get_session_factory())() as db:
                await mark_finished(db, key)
        except SQLAlchemyError:
            logger.warning("vimo_operation_completion_unavailable operation=%s", key[1])


async def mark_finished(
    db: AsyncSession, key: tuple[uuid.UUID, str, uuid.UUID]
) -> None:
    user_id, operation, request_id = key
    await db.execute(
        update(AssistantOperation)
        .where(
            AssistantOperation.user_id == user_id,
            AssistantOperation.operation == operation,
            AssistantOperation.request_id == request_id,
        )
        .values(finished=True)
    )
    await db.commit()


@asynccontextmanager
async def admitted_operation(
    db: AsyncSession,
    settings: Settings,
    user_id: uuid.UUID,
    operation: str,
    request_id: uuid.UUID | None,
    payload: dict,
) -> AsyncIterator[None]:
    key = await accept_operation(db, settings, user_id, operation, request_id, payload)
    await db.commit()
    try:
        yield
    finally:
        if key is not None:
            with CancelScope(shield=True):
                try:
                    await mark_finished(db, key)
                except SQLAlchemyError:
                    await db.rollback()
                    logger.warning(
                        "vimo_operation_completion_unavailable operation=%s", operation
                    )
