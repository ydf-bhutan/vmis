"""Celery workers reuse one async event loop/pool per process, never per task."""

import asyncio
import logging
import time
import uuid

from celery.signals import worker_process_shutdown, worker_shutdown
from redis.asyncio import Redis
from sqlalchemy import update

from app.core.config import get_settings
from app.db.session import close_database_connection, get_session_factory
from app.integrations.celery import celery_app
from app.integrations.email import SMTPTransport
from app.modules.emails import repositories
from app.modules.emails.models import EmailJob
from app.modules.emails.services.worker import EmailWorker
from app.modules.notifications.services.dispatch import dispatch_batch
from app.modules.notifications.services.publisher import (
    publish_email_jobs,
    publish_signals,
)
from app.modules.onboarding.services.common import now

logger = logging.getLogger("vmis.notifications")
_runner = None
_mail_worker = None
_next_cleanup = 0.0
CLEANUP_INTERVAL_SECONDS = 600


def run(coroutine):
    global _runner
    if _runner is None:
        _runner = asyncio.Runner()
    return _runner.run(coroutine)


async def tick():
    global _next_cleanup
    settings = get_settings()
    if not settings.notifications_enabled:
        return
    sessions = get_session_factory()
    async with sessions() as db:
        from app.modules.announcements.services.announcements import publish_due
        from app.modules.events.services.certificate_generation import (
            reconcile_certificates,
        )
        from app.modules.events.services.events import (
            finalize_due_event_attendance,
            send_upcoming_attendance_scan_reminders,
        )
        from app.modules.events.services.settings import finalize_due_events

        await publish_due(db)
        await finalize_due_event_attendance(db)
        await finalize_due_events(db)
        await send_upcoming_attendance_scan_reminders(db)
        await reconcile_certificates(db)
        await dispatch_batch(db, settings)
    await publish_email_jobs(sessions, settings, celery_app)
    await publish_signals(sessions, settings)
    from app.modules.files.services.image_variants import publish_image_variant_jobs

    try:
        await publish_image_variant_jobs(sessions, settings, celery_app)
    except Exception:  # noqa: BLE001 - Image jobs stay durable; never block notifications.
        logger.warning("image_variant_publish_failed")
    if time.monotonic() >= _next_cleanup:
        from app.modules.notifications.services.cleanup import cleanup

        await cleanup(sessions, settings)
        _next_cleanup = time.monotonic() + CLEANUP_INTERVAL_SECONDS
    redis = Redis.from_url(
        settings.redis_url.get_secret_value(),
        socket_connect_timeout=2,
        socket_timeout=2,
    )
    try:
        async with redis.pipeline(transaction=True) as pipeline:
            pipeline.delete(f"{settings.notification_namespace}:tick-scheduled")
            pipeline.set(
                f"{settings.notification_namespace}:tick-healthy",
                "1",
                ex=settings.notifications_reconcile_health_seconds,
            )
            await pipeline.execute()
    finally:
        await redis.aclose()


# The schedule is the retry: per-task retries would multiply during an outage.
@celery_app.task(name="vmis.notifications.tick")
def notification_tick():
    try:
        run(tick())
    except Exception:  # noqa: BLE001 - Replace sensitive driver/provider errors before Celery logs them.
        # Keep database/provider messages, credentials and private context out of Celery logs.
        raise RuntimeError(
            "Notification reconciliation failed; durable work is retained"
        ) from None


async def deliver(identifier: uuid.UUID, token: uuid.UUID):
    global _mail_worker
    settings = get_settings()
    if not settings.email_enabled:
        return
    if _mail_worker is None:
        _mail_worker = EmailWorker(
            get_session_factory(), settings, SMTPTransport(settings)
        )
    if _mail_worker.pause_until > now():
        async with get_session_factory()() as db:
            await db.execute(
                update(EmailJob)
                .where(
                    EmailJob.id == identifier,
                    EmailJob.broker_token == token,
                    EmailJob.status == "PENDING",
                )
                .values(
                    available_at=_mail_worker.pause_until,
                    broker_token=None,
                    broker_lease_until=None,
                )
            )
            await db.commit()
        return
    async with get_session_factory()() as db:
        claimed = await repositories.claim_one(
            db,
            identifier,
            token,
            owner=_mail_worker.owner,
            lease_seconds=settings.email_job_lease_seconds,
            max_attempts=settings.email_max_attempts,
        )
    if claimed:
        await _mail_worker.deliver(identifier)


@celery_app.task(
    name="vmis.notifications.deliver_email",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_jitter=True,
    max_retries=5,
)
def deliver_email(identifier: str, token: str):
    try:
        run(deliver(uuid.UUID(identifier), uuid.UUID(token)))
    except Exception:  # noqa: BLE001 - Replace sensitive driver/provider errors before Celery logs them.
        raise RuntimeError(
            "Email execution failed; database lease remains recoverable"
        ) from None


@worker_shutdown.connect
@worker_process_shutdown.connect
def shutdown(**kwargs):
    global _runner, _mail_worker
    if _runner:

        async def close():
            if _mail_worker:
                await _mail_worker.transport.close()
            await close_database_connection()

        _runner.run(close())
        _runner.close()
        _runner, _mail_worker = None, None
