"""Summarize a long chat after a reply, so that nobody waits for it."""

import logging
import uuid

from anyio import CancelScope
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.modules.assistant.models import AssistantConversationTurn as Turn
from app.modules.assistant.providers import ProviderConfig
from app.modules.assistant.schemas.assistant import PersistentChatRequest
from app.modules.assistant.services import conversations, memory
from app.modules.assistant.services.runtime import AssistantRuntime
from app.modules.assistant.services.spending import budget_scope

# Shorter than conversations.COMPACTING_DURATION, after which the chat stops showing it.
SECONDS = 90
logger = logging.getLogger("uvicorn.error")


async def start(
    runtime: AssistantRuntime,
    settings: Settings,
    config: ProviderConfig,
    factory: async_sessionmaker[AsyncSession],
    user_id: uuid.UUID,
    data: PersistentChatRequest,
) -> None:
    """Begin when the chat has grown too long. The saved reply never depends on it."""
    if not runtime.has_room:
        return
    try:
        async with factory() as db:
            conversation = await conversations.owned_conversation(
                db, user_id, data.conversation_id, lock=True
            )
            turn = await db.get(Turn, (conversation.id, data.turn_id))
            if turn is None or await conversations.is_compacting(db, conversation.id):
                return
            batch = await memory.load_automatic_batch(
                db, conversation, turn.position, memory.AFTER_REPLY
            )
            if not batch:
                return
            await conversations.begin_background_compaction(db, turn)
            summary, through = conversation.summary, conversation.summarized_through
    except Exception as exc:  # noqa: BLE001 - It is tried again after the next reply.
        logger.warning("vimo_memory_start_failed error=%s", type(exc).__name__)
        return

    async def work() -> None:
        result = None
        try:
            with budget_scope(settings, factory):
                result = await memory.compact(
                    config, runtime.http, summary, batch, timeout=SECONDS
                )
        except HTTPException:
            # The monthly budget is used up; the chat keeps its recent turns.
            pass
        finally:
            with CancelScope(shield=True):
                try:
                    async with factory() as db:
                        await conversations.finish_background_compaction(
                            db,
                            user_id,
                            data.conversation_id,
                            data.turn_id,
                            through,
                            result,
                        )
                except Exception as exc:  # noqa: BLE001 - The chat may be deleted.
                    logger.warning(
                        "vimo_memory_finish_failed error=%s", type(exc).__name__
                    )

    runtime.run_in_background(work())
