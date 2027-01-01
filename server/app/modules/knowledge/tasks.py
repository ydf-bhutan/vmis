"""Celery entry point for the knowledge worker (IDs and lease tokens only)."""

import uuid

from app.core.config import get_settings
from app.db.session import get_session_factory
from app.integrations.celery import celery_app
from app.integrations.object_storage import get_object_storage
from app.modules.knowledge.services import guide_index
from app.modules.knowledge.services.jobs import QUEUE, TASK_NAME
from app.modules.knowledge.services.reader import TIMEOUT_SECONDS
from app.modules.knowledge.services.worker import run_job

# Share the worker's single event loop: the database pool is bound to it.
from app.modules.notifications.tasks import (
    no_work,
    record_activity,
    run,
    run_scheduled,
)


@celery_app.task(
    name=TASK_NAME,
    # Reading stops itself first; these only catch a stuck worker.
    soft_time_limit=TIMEOUT_SECONDS + 240,
    time_limit=TIMEOUT_SECONDS + 300,
)
def run_knowledge_job(job_id: str, token: str) -> None:
    try:
        run(record_activity(QUEUE))
        run(
            run_job(
                get_session_factory(),
                get_settings(),
                get_object_storage(),
                uuid.UUID(job_id),
                uuid.UUID(token),
            )
        )
    except Exception as error:  # noqa: BLE001 - Keep document details out of Celery logs.
        # The lease expires and the next tick sends the durable job again.
        raise RuntimeError(
            f"Knowledge job failed ({type(error).__name__}); it will run again"
        ) from None


@celery_app.task(name=guide_index.TASK_NAME, soft_time_limit=600, time_limit=660)
def index_guides() -> None:
    run(guide_index.index_guides(get_session_factory(), get_settings()))


@celery_app.task(name="vmis.knowledge.heartbeat")
def heartbeat() -> None:
    run(run_scheduled(QUEUE, no_work))
