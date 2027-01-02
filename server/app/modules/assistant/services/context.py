"""Let an owner shorten what Vimo remembers of one conversation."""

import asyncio
import time
import uuid
from collections.abc import Coroutine
from typing import Any

from anyio import CancelScope
from fastapi import HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.modules.assistant.models import AssistantConversation
from app.modules.assistant.providers import ProviderConfig
from app.modules.assistant.schemas.assistant import ConversationCompacted
from app.modules.assistant.services import admission, conversations, memory
from app.modules.assistant.services.provider_access import (
    active_provider,
    consume_request,
)
from app.modules.assistant.services.runtime import AssistantRuntime
from app.modules.assistant.services.spending import budget_scope
from app.modules.assistant.services.usage import admitted_operation

OPERATION = "chat_compaction"
# Both stay below the 240-second turn and admission leases. One step allows for
# a local model that has to load first.
STEP_SECONDS = 90
TOTAL_SECONDS = 150
DISCONNECT_POLL_SECONDS = 0.25


async def while_connected[T](request: Request, work: Coroutine[Any, Any, T]) -> T:
    """Cancel the work, and wait for its cleanup, when the client goes away."""
    task = asyncio.create_task(work)
    try:
        while not task.done():
            await asyncio.wait({task}, timeout=DISCONNECT_POLL_SECONDS)
            if not task.done() and await request.is_disconnected():
                raise HTTPException(499, "The request was cancelled.")
        return task.result()
    finally:
        if not task.done():
            task.cancel()
            with CancelScope(shield=True):
                await asyncio.gather(task, return_exceptions=True)


async def compact_conversation(
    db: AsyncSession,
    settings: Settings,
    runtime: AssistantRuntime,
    user_id: uuid.UUID,
    conversation_id: uuid.UUID,
    request_id: uuid.UUID,
) -> ConversationCompacted:
    """Summarize every older turn now, unless the chat is still short."""
    conversation = await conversations.owned_conversation(db, user_id, conversation_id)
    if not memory.can_compact(conversation):
        return ConversationCompacted(compacted=False)
    config, _ = await active_provider(db, settings)
    await consume_request(db, settings, user_id)
    await db.commit()
    async with admission.provider_slot(runtime.redis, settings, user_id, OPERATION):
        # Claim before counting the daily request, so a busy chat costs nothing.
        conversation, claim = await conversations.claim_context(
            db, user_id, conversation_id
        )
        try:
            if not memory.can_compact(conversation):
                return ConversationCompacted(compacted=False)
            async with admitted_operation(
                db,
                settings,
                user_id,
                OPERATION,
                request_id,
                {"conversation_id": str(conversation_id)},
            ):
                try:
                    with budget_scope(settings):
                        return await _summarize_older_turns(
                            db, config, runtime, conversation, claim
                        )
                finally:
                    with CancelScope(shield=True):
                        await db.rollback()
        finally:
            with CancelScope(shield=True):
                await db.rollback()
                await conversations.release_context(db, user_id, conversation_id, claim)


async def _summarize_older_turns(
    db: AsyncSession,
    config: ProviderConfig,
    runtime: AssistantRuntime,
    conversation: AssistantConversation,
    claim: uuid.UUID,
) -> ConversationCompacted:
    """Work through bounded batches, saving each so later trouble loses nothing."""
    deadline = time.monotonic() + TOTAL_SECONDS
    compacted = False
    while batch := await memory.load_requested_batch(db, conversation):
        # Do not hold a transaction while the provider responds.
        await db.commit()
        left = deadline - time.monotonic()
        if left <= 0:
            break
        try:
            step = await memory.compact(
                config,
                runtime.http,
                conversation.summary,
                batch,
                timeout=min(STEP_SECONDS, left),
            )
        except HTTPException:
            if not compacted:
                raise
            break
        # The saved row is the one held here, so the next batch starts after it.
        if step is None or not await conversations.save_compaction(
            db, conversation.owner_id, conversation.id, claim, step
        ):
            break
        compacted = True
    else:
        return ConversationCompacted(compacted=compacted)
    if not compacted:
        raise HTTPException(
            503,
            "Vimo could not summarize this chat. Nothing was changed. Please try again.",
        )
    return ConversationCompacted(compacted=True, remaining=True)
