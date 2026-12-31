"""Run one background job from claim to finish."""

import logging
import uuid

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.integrations.object_storage.base import ObjectStorageBackend
from app.modules.knowledge.constants import JobKind
from app.modules.knowledge.services import jobs
from app.modules.knowledge.services.indexing import index_document
from app.modules.knowledge.services.processing import process_version

logger = logging.getLogger("vmis.knowledge")


async def run_job(
    sessions: async_sessionmaker[AsyncSession],
    settings: Settings,
    storage: ObjectStorageBackend,
    job_id: uuid.UUID,
    token: uuid.UUID,
) -> None:
    async with sessions() as db:
        job = await jobs.claim(db, job_id, token)
    if job is None:
        return
    try:
        async with jobs.held(sessions, job):
            if job.kind == JobKind.PROCESS:
                await process_version(sessions, storage, job)
            else:
                await index_document(sessions, settings, job)
    except jobs.LeaseLost:
        logger.info("knowledge_job_superseded job_id=%s", job.id)
