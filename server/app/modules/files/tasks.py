"""Celery entry point for background image variants (IDs and lease tokens only)."""

import uuid

from app.core.config import get_settings
from app.db.session import get_session_factory
from app.integrations.celery import celery_app
from app.integrations.object_storage import get_object_storage
from app.modules.files.services.image_variants import TASK_NAME, process_image_variant

# Share the worker's single event loop: the database pool is bound to it.
from app.modules.notifications.tasks import run


@celery_app.task(name=TASK_NAME)
def optimize_image(file_id: str, token: str) -> None:
    try:
        run(
            process_image_variant(
                get_session_factory(),
                get_settings(),
                get_object_storage(),
                uuid.UUID(file_id),
                uuid.UUID(token),
            )
        )
    except Exception:  # noqa: BLE001 - Keep provider/database details out of Celery logs.
        # The lease expires and the reconcile tick republishes the durable job.
        raise RuntimeError(
            "Image variant failed; the durable job is retained"
        ) from None
