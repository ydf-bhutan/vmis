"""Durable background jobs: hand out, claim, keep and finish.

PostgreSQL decides what must run. A short lease is renewed while work continues, so
a job from a crashed worker starts again within minutes.
"""

import asyncio
import logging
import time
import uuid
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from starlette.concurrency import run_in_threadpool

from app.core.config import Settings
from app.modules.knowledge.constants import JobKind, JobStatus
from app.modules.knowledge.models import KnowledgeJob

logger = logging.getLogger("vmis.knowledge")

TASK_NAME = "vmis.knowledge.run"
QUEUE = "knowledge"
# Waiting in the queue, and between two renewals while running.
PUBLISH_LEASE_SECONDS = 900
RUN_LEASE_SECONDS = 120
RENEW_SECONDS = 30
MAX_WAITING = 10
MAX_PROCESS_ATTEMPTS = 5
MAX_RETRY_DELAY_SECONDS = 900
ACTIVE = (JobStatus.PENDING, JobStatus.RUNNING)
BACKLOG_CHECK_SECONDS = 300
# Nobody has started a job this long, or a service it needs keeps failing.
BACKLOG_MINUTES = 30
BACKLOG_ATTEMPTS = 6
_next_backlog_check = 0.0


@dataclass(frozen=True)
class Claim:
    id: uuid.UUID
    token: uuid.UUID
    kind: JobKind
    document_id: uuid.UUID
    version_id: uuid.UUID | None
    generation: int
    attempts: int


class LeaseLost(Exception):
    """Another worker has the job, or it was asked for again."""


def _now() -> datetime:
    return datetime.now(UTC)


async def publish_jobs(
    sessions: async_sessionmaker[AsyncSession], settings: Settings, celery: Any
) -> int:
    """Reserve due jobs and send their IDs to the knowledge worker."""
    current = _now()
    async with sessions() as db:
        waiting = await db.scalar(
            select(func.count())
            .select_from(KnowledgeJob)
            .where(KnowledgeJob.status.in_(ACTIVE), KnowledgeJob.lease_until > current)
        )
        capacity = MAX_WAITING - (waiting or 0)
        if capacity <= 0:
            return 0
        rows = list(
            await db.scalars(
                select(KnowledgeJob)
                .where(
                    KnowledgeJob.status.in_(ACTIVE),
                    KnowledgeJob.next_attempt_at <= current,
                    or_(
                        KnowledgeJob.lease_until.is_(None),
                        KnowledgeJob.lease_until <= current,
                    ),
                )
                .order_by(KnowledgeJob.next_attempt_at, KnowledgeJob.id)
                .limit(capacity)
                .with_for_update(skip_locked=True)
            )
        )
        for row in rows:
            row.lease_token = uuid.uuid4()
            row.lease_until = current + timedelta(seconds=PUBLISH_LEASE_SECONDS)
        tasks = [(row.id, row.lease_token) for row in rows]
        await db.commit()
    for index, (job_id, token) in enumerate(tasks):
        try:
            await run_in_threadpool(
                celery.send_task,
                TASK_NAME,
                args=[str(job_id), str(token)],
                queue=f"{settings.notification_namespace}.{QUEUE}",
                expires=PUBLISH_LEASE_SECONDS,
            )
        except Exception:  # noqa: BLE001 - Broker outage: release now, retry next tick.
            await _release(sessions, tasks[index:])
            logger.warning("knowledge_job_publish_failed")
            return index
    return len(tasks)


async def report_backlog(sessions: async_sessionmaker[AsyncSession]) -> int:
    """Log, every few minutes, when document work is stuck. Alerts watch for this."""
    global _next_backlog_check
    if time.monotonic() < _next_backlog_check:
        return 0
    _next_backlog_check = time.monotonic() + BACKLOG_CHECK_SECONDS
    async with sessions() as db:
        stuck = await db.scalar(
            select(func.count())
            .select_from(KnowledgeJob)
            .where(
                KnowledgeJob.status == JobStatus.PENDING,
                or_(
                    KnowledgeJob.next_attempt_at
                    < _now() - timedelta(minutes=BACKLOG_MINUTES),
                    KnowledgeJob.attempts >= BACKLOG_ATTEMPTS,
                ),
            )
        )
    if stuck:
        logger.warning("knowledge_backlog stuck_jobs=%s", stuck)
    return stuck or 0


async def _release(sessions: async_sessionmaker[AsyncSession], tasks) -> None:
    async with sessions() as db:
        await db.execute(
            update(KnowledgeJob)
            .where(KnowledgeJob.lease_token.in_([token for _, token in tasks]))
            .values(lease_token=None, lease_until=None)
        )
        await db.commit()


async def claim(db: AsyncSession, job_id: uuid.UUID, token: uuid.UUID) -> Claim | None:
    row = await _locked(db, job_id, token)
    if row is None:
        return None
    row.status = JobStatus.RUNNING
    row.attempts += 1
    row.lease_until = _now() + timedelta(seconds=RUN_LEASE_SECONDS)
    result = Claim(
        row.id,
        token,
        JobKind(row.kind),
        row.document_id,
        row.version_id,
        row.generation,
        row.attempts,
    )
    await db.commit()
    return result


@asynccontextmanager
async def held(sessions: async_sessionmaker[AsyncSession], job: Claim):
    """Renew the lease during the block, and stop the work if it is lost."""
    task = asyncio.current_task()
    lost = False

    async def renew() -> None:
        nonlocal lost
        while True:
            await asyncio.sleep(RENEW_SECONDS)
            async with sessions() as db:
                kept = await db.scalar(
                    update(KnowledgeJob)
                    .where(
                        KnowledgeJob.id == job.id, KnowledgeJob.lease_token == job.token
                    )
                    .values(lease_until=_now() + timedelta(seconds=RUN_LEASE_SECONDS))
                    .returning(KnowledgeJob.id)
                )
                await db.commit()
            if kept is None:
                lost = True
                if task:
                    task.cancel()
                return

    renewal = asyncio.create_task(renew())
    try:
        yield
    except asyncio.CancelledError:
        if not lost:
            raise
        if task:
            task.uncancel()
        raise LeaseLost from None
    finally:
        renewal.cancel()
        await asyncio.gather(renewal, return_exceptions=True)


async def confirm(db: AsyncSession, job: Claim) -> None:
    """Lock the job inside the transaction that saves its result."""
    if await _locked(db, job.id, job.token) is None:
        raise LeaseLost


async def finish(
    db: AsyncSession, job: Claim, *, error: str | None = None, retry: bool = False
) -> None:
    """Record the outcome in the caller's transaction, which then commits."""
    row = await _locked(db, job.id, job.token)
    if row is None:
        raise LeaseLost
    row.lease_token = row.lease_until = None
    row.last_error = error
    if retry:
        row.status = JobStatus.PENDING
        row.next_attempt_at = _now() + retry_delay(job.attempts)
    else:
        row.status = JobStatus.FAILED if error else JobStatus.DONE


def retry_delay(attempts: int) -> timedelta:
    return timedelta(
        seconds=min(MAX_RETRY_DELAY_SECONDS, 15 * 2 ** min(max(0, attempts - 1), 10))
    )


async def _locked(
    db: AsyncSession, job_id: uuid.UUID, token: uuid.UUID
) -> KnowledgeJob | None:
    # A new request clears the token, so an outdated run can never save its result.
    row = await db.scalar(
        select(KnowledgeJob)
        .where(
            KnowledgeJob.id == job_id,
            KnowledgeJob.lease_token == token,
            KnowledgeJob.status.in_(ACTIVE),
        )
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if row is None:
        await db.rollback()
    return row
