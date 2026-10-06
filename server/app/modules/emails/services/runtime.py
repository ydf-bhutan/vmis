import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from app.core.config import Settings
from app.db.session import get_session_factory
from app.integrations.email import SMTPTransport
from app.modules.emails.services.logging import configure_email_logging
from app.modules.emails.services.worker import EmailWorker

logger = logging.getLogger("vmis.email")


@asynccontextmanager
async def app_email_worker(settings: Settings) -> AsyncIterator[None]:
    """Run a managed background task with the same durable queue as the CLI worker."""
    if not settings.email_enabled or not settings.email_worker_in_app:
        yield
        return
    configure_email_logging()
    stop = asyncio.Event()
    worker = EmailWorker(get_session_factory(), settings, SMTPTransport(settings))
    task = asyncio.create_task(worker.run(stop), name="vmis-email-worker")
    logger.info("email_worker_started_in_app")
    try:
        yield
    finally:
        stop.set()
        try:
            await asyncio.wait_for(task, settings.email_smtp_timeout_seconds + 5)
        except TimeoutError:
            logger.warning("email_worker_shutdown_timeout")
        finally:
            logger.info("email_worker_stopped_in_app")
