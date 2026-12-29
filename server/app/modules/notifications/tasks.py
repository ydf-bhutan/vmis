"""Celery workers reuse one async event loop/pool per process, never per task."""

import asyncio
import logging
import time
import uuid

from celery.signals import worker_init, worker_process_shutdown, worker_shutdown
from redis.asyncio import Redis
from redis.exceptions import LockNotOwnedError

from app.core.config import get_settings
from app.db.session import close_database_connection, get_session_factory
from app.integrations.celery import celery_app
from app.integrations.email import SMTPTransport
from app.modules.audit.capture import correlation
from app.modules.emails import repositories
from app.modules.emails.services.logging import configure_email_logging
from app.modules.emails.services.quota import oldest_ready_critical
from app.modules.emails.services.settings import effective_email_settings
from app.modules.emails.services.worker import EmailWorker
from app.modules.notifications.services.dispatch import dispatch_batch
from app.modules.notifications.services.publisher import (
    publish_email_jobs,
    publish_signals,
)
from app.modules.notifications.services.scheduler import RUN_LEASE_SECONDS
from app.modules.onboarding.services.common import now

logger = logging.getLogger("vmis.notifications")
_runner = None
_mail_worker = None
_next_cleanup = 0.0
CLEANUP_INTERVAL_SECONDS = 600


@worker_init.connect
def configure_worker_email_logging(**kwargs):
    configure_email_logging()


def run(coroutine):
    global _runner
    if _runner is None:
        _runner = asyncio.Runner()
    return _runner.run(coroutine)


async def tick():
    settings = get_settings()
    sessions = get_session_factory()
    async with sessions() as db:
        await dispatch_batch(db, settings, verification_only=True)
        email_settings = await effective_email_settings(db, settings)

    async def fanout():
        async with sessions() as db:
            await dispatch_batch(db, settings, verification_only=False)
        await publish_signals(sessions, settings)

    results = await asyncio.gather(
        fanout(),
        publish_email_jobs(sessions, email_settings, celery_app),
        return_exceptions=True,
    )
    if any(isinstance(result, BaseException) for result in results):
        raise RuntimeError("Unable to publish notification work")


async def maintenance():
    global _next_cleanup
    settings = get_settings()
    sessions = get_session_factory()
    async with sessions() as db:
        from app.modules.announcements.services.announcements import publish_due
        from app.modules.events.services.certificate_generation import (
            reconcile_certificates,
        )
        from app.modules.events.services.events import (
            finalize_due_event_attendance,
        )
        from app.modules.events.services.reminders import (
            send_upcoming_attendance_scan_reminders,
        )
        from app.modules.events.services.settings import finalize_due_events

        await publish_due(db)
        await finalize_due_event_attendance(db)
        await finalize_due_events(db)
        await send_upcoming_attendance_scan_reminders(db)
        await reconcile_certificates(db)
    from app.modules.files.services.image_variants import publish_image_variant_jobs

    try:
        await publish_image_variant_jobs(sessions, settings, celery_app)
    except Exception:  # noqa: BLE001 - Image jobs stay durable; never block notifications.
        logger.warning("image_variant_publish_failed")
    if time.monotonic() >= _next_cleanup:
        from app.modules.notifications.services.cleanup import cleanup

        await cleanup(sessions, settings)
        _next_cleanup = time.monotonic() + CLEANUP_INTERVAL_SECONDS


async def run_scheduled(queue: str, work):
    settings = get_settings()
    if queue not in {"audit", "audit_ingest"} and not settings.notifications_enabled:
        return
    namespace = settings.notification_namespace
    redis = Redis.from_url(
        settings.redis_url.get_secret_value(),
        socket_connect_timeout=2,
        socket_timeout=2,
    )
    lock = redis.lock(
        f"{namespace}:{queue}:running", timeout=RUN_LEASE_SECONDS, blocking=False
    )
    try:
        if not await lock.acquire():
            return
        try:
            await redis.delete(f"{namespace}:{queue}:scheduled")
            await work()
            key = {
                "notifications": "tick-healthy",
                "maintenance": "maintenance-healthy",
                "audit": "audit-cleanup-healthy",
                "audit_ingest": "audit-ingest-healthy",
            }[queue]
            await redis.set(
                f"{namespace}:{key}",
                "1",
                ex=settings.notifications_reconcile_health_seconds,
            )
            if queue == "notifications":
                try:
                    if await redis.set(
                        f"{namespace}:email:backlog-check", "1", nx=True, ex=60
                    ):
                        current = now()
                        async with get_session_factory()() as db:
                            oldest = await oldest_ready_critical(db, current)
                        if oldest and (current - oldest).total_seconds() >= 60:
                            logger.warning(
                                "critical_email_backlog age_seconds=%d",
                                int((current - oldest).total_seconds()),
                            )
                except Exception:  # noqa: BLE001 - Metrics failure must not change dispatch state.
                    logger.warning("email_backlog_check_unavailable")
        finally:
            try:
                await lock.release()
            except LockNotOwnedError:
                logger.warning("notification_schedule_lease_lost queue=%s", queue)
    finally:
        await redis.aclose()


# The schedule is the retry: per-task retries would multiply during an outage.
@celery_app.task(name="vmis.notifications.tick")
def notification_tick():
    try:
        run(run_scheduled("notifications", tick))
    except Exception:  # noqa: BLE001 - Replace sensitive driver/provider errors before Celery logs them.
        # Keep database/provider messages, credentials and private context out of Celery logs.
        raise RuntimeError(
            "Notification reconciliation failed; durable work is retained"
        ) from None


@celery_app.task(name="vmis.notifications.maintenance", bind=True)
def notification_maintenance(self):
    token = correlation.set(
        uuid.UUID(self.request.id) if self.request.id else uuid.uuid4()
    )
    try:
        run(run_scheduled("maintenance", maintenance))
    except Exception:  # noqa: BLE001 - Keep storage and database errors out of task logs.
        raise RuntimeError(
            "Notification maintenance failed; durable work is retained"
        ) from None
    finally:
        correlation.reset(token)


async def deliver(identifier: uuid.UUID, token: uuid.UUID):
    global _mail_worker
    sessions = get_session_factory()
    async with sessions() as db:
        settings = await effective_email_settings(db, get_settings())
        if not settings.email_enabled:
            return
        if _mail_worker is None or _mail_worker.settings != settings:
            if _mail_worker is not None:
                await _mail_worker.transport.close()
            _mail_worker = EmailWorker(sessions, settings, SMTPTransport(settings))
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
