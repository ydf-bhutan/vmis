"""Resolve the active Vimo model and apply the shared request budget."""

import uuid
from typing import cast

from fastapi import HTTPException
from sqlalchemy import case, func, or_, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.modules.assistant.models import (
    AssistantChatRateLimit,
    AssistantCredential,
    AssistantSettings,
)
from app.modules.assistant.providers import ProviderError, resolve_provider
from app.modules.assistant.schemas.assistant import Provider
from app.modules.assistant.services.credentials import decrypt_key


async def active_provider(db: AsyncSession, settings: Settings):
    row = await db.get(AssistantSettings, 1)
    if not row or not row.enabled:
        raise HTTPException(503, "Vimo is not configured. Contact an administrator.")
    try:
        credential = await db.get(AssistantCredential, row.provider)
        saved_key = (
            decrypt_key(settings, row.provider, credential.ciphertext)
            if credential
            else None
        )
        config = resolve_provider(
            settings, cast(Provider, row.provider), row.model, saved_key
        )
        return config, row.version
    except ProviderError as exc:
        raise HTTPException(503, str(exc)) from None


async def consume_request(db: AsyncSession, settings: Settings, user_id: uuid.UUID):
    window = text("INTERVAL '1 minute'")
    expired = AssistantChatRateLimit.window_started_at <= func.now() - window
    allowed = await db.scalar(
        insert(AssistantChatRateLimit)
        .values(user_id=user_id, window_started_at=func.now(), request_count=1)
        .on_conflict_do_update(
            index_elements=[AssistantChatRateLimit.user_id],
            set_={
                "window_started_at": case(
                    (expired, func.now()),
                    else_=AssistantChatRateLimit.window_started_at,
                ),
                "request_count": case(
                    (expired, 1), else_=AssistantChatRateLimit.request_count + 1
                ),
            },
            where=or_(
                expired,
                AssistantChatRateLimit.request_count
                < settings.vimo_chat_requests_per_minute,
            ),
        )
        .returning(AssistantChatRateLimit.request_count)
    )
    if allowed is None:
        seconds = await db.scalar(
            select(
                func.ceil(
                    func.extract(
                        "epoch",
                        AssistantChatRateLimit.window_started_at
                        + window
                        - func.clock_timestamp(),
                    )
                )
            ).where(AssistantChatRateLimit.user_id == user_id)
        )
        raise HTTPException(
            429,
            "Too many requests. Please try again shortly.",
            headers={
                "Retry-After": str(max(1, int(seconds or 0))),
                "Cache-Control": "no-store",
            },
        )
