"""Celery entry points consumed by the dedicated audit worker."""

from collections.abc import Awaitable, Callable

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_session_factory
from app.integrations.celery import celery_app
from app.modules.audit.services.ingestion import drain_batch
from app.modules.audit.services.retention import run_due_cleanup
from app.modules.notifications.services.scheduler import (
    AUDIT_CLEANUP_TASK,
    AUDIT_INGEST_TASK,
)
from app.modules.notifications.tasks import run, run_scheduled


def run_audit_task(
    queue: str, work: Callable[[AsyncSession], Awaitable[object]]
) -> None:
    async def with_session() -> None:
        async with get_session_factory()() as db:
            await work(db)

    try:
        run(run_scheduled(queue, with_session))
    except Exception:  # noqa: BLE001 - Validation and SQL errors may contain evidence.
        raise RuntimeError(
            f"Audit task {queue} failed; scheduled reconciliation will retry"
        ) from None


@celery_app.task(name=AUDIT_INGEST_TASK)
def audit_ingest() -> None:
    run_audit_task("audit_ingest", drain_batch)


@celery_app.task(name=AUDIT_CLEANUP_TASK)
def audit_cleanup() -> None:
    run_audit_task("audit", run_due_cleanup)
