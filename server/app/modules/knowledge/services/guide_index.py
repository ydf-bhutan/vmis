"""Compute the meaning of guide texts in the background, after an edit or update."""

import logging
import time
from typing import Any

import httpx
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from starlette.concurrency import run_in_threadpool

from app.core.config import Settings
from app.modules.assistant.guidance.embeddings import EmbeddingUnavailable, embed
from app.modules.knowledge.models import KnowledgeGuideVector
from app.modules.knowledge.services.guides import CurrentGuide, current_guides
from app.modules.knowledge.services.jobs import QUEUE

logger = logging.getLogger("vmis.knowledge")
TASK_NAME = "vmis.knowledge.guides"
CHECK_SECONDS = 60
BATCH = 16
_next_check = 0.0


async def _missing(db: AsyncSession) -> tuple[list[CurrentGuide], set[str]]:
    """Guides without a stored meaning, and stored ones no guide uses."""
    guides = {guide.text_hash: guide for guide in await current_guides(db)}
    stored = set(await db.scalars(select(KnowledgeGuideVector.text_hash)))
    return [guides[key] for key in guides.keys() - stored], stored - guides.keys()


async def request_guide_index(
    sessions: async_sessionmaker[AsyncSession], settings: Settings, broker: Any
) -> bool:
    """Ask the worker, at most once a minute, when a text is new."""
    global _next_check
    if time.monotonic() < _next_check:
        return False
    _next_check = time.monotonic() + CHECK_SECONDS
    async with sessions() as db:
        missing, unused = await _missing(db)
    if not missing and not unused:
        return False
    await run_in_threadpool(
        broker.send_task,
        TASK_NAME,
        queue=f"{settings.notification_namespace}.{QUEUE}",
        expires=CHECK_SECONDS,
    )
    return True


async def index_guides(
    sessions: async_sessionmaker[AsyncSession], settings: Settings
) -> int:
    """Safe to repeat and to run twice. Until then, guides are found by words."""
    async with sessions() as db:
        missing, unused = await _missing(db)
    done = 0
    async with httpx.AsyncClient(follow_redirects=False) as client:
        for start in range(0, len(missing), BATCH):
            batch = missing[start : start + BATCH]
            try:
                vectors = await embed(
                    client, settings, [guide.text for guide in batch], query=False
                )
            except EmbeddingUnavailable:
                logger.warning("knowledge_guides_waiting reason=embedding")
                return done
            async with sessions() as db:
                await db.execute(
                    insert(KnowledgeGuideVector)
                    .values(
                        [
                            {"text_hash": guide.text_hash, "embedding": vector}
                            for guide, vector in zip(batch, vectors, strict=True)
                        ]
                    )
                    .on_conflict_do_nothing()
                )
                await db.commit()
            done += len(batch)
    if unused:
        async with sessions() as db:
            await db.execute(
                delete(KnowledgeGuideVector).where(
                    KnowledgeGuideVector.text_hash.in_(unused)
                )
            )
            await db.commit()
    logger.info("knowledge_guides_ready count=%s", done)
    return done
