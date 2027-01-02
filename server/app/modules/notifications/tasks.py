"""Celery workers reuse one async event loop/pool per process, never per task."""

import asyncio
import logging
import time
import uuid

from celery.exceptions import SoftTimeLimitExceeded
from celery.signals import worker_init, worker_process_shutdown, worker_shutdown
from redis.asyncio import Redis
from redis.exceptions import LockNotOwnedError, RedisError

from app.core.config import get_settings
from app.db.session import close_database_connection, get_session_factory
from app.integrations.celery import celery_app
from app.integrations.email import SMTPTransport
from app.modules.audit.services.snapshots import correlation
from app.modules.emails.repositories import jobs as repositories
from app.modules.emails.services.logging import configure_email_logging
from app.modules.emails.services.monitoring import (
    OUTAGES,
    delivery_issues,
    report_delivery_issues,
)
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
HEALTH_KEYS = {
    "notifications": "tick-healthy",
    "maintenance": "maintenance-healthy",
    "audit": "audit-cleanup-healthy",
    "audit_ingest": "audit-ingest-healthy",
    "email_critical": "tick-email-critical-healthy",
    "email": "tick-email-healthy",
    "knowledge": "knowledge-healthy",
}
EMAIL_HEARTBEAT_SECONDS = 180
# These queues do not run scheduled work, so a heartbeat proves their worker is alive.
HEARTBEAT_SECONDS = {
    "email": EMAIL_HEARTBEAT_SECONDS,
    "email_critical": EMAIL_HEARTBEAT_SECONDS,
    # Longer than the longest document job, which occupies the whole worker.
    "knowledge": 1800,
}
_next_heartbeats: dict[str, float] = {}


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
    """Run each step on its own, so one broken record cannot stop the others."""
    from app.modules.announcements.services.publishing import publish_due
    from app.modules.events.services.attendance_finalization import (
        finalize_due_event_attendance,
    )
    from app.modules.events.services.certificate_generation import (
        reconcile_certificates,
    )
    from app.modules.events.services.reminders import (
        invite_event_feedback,
        send_upcoming_attendance_scan_reminders,
    )
    from app.modules.events.services.settings import finalize_due_events
    from app.modules.files.services.image_variants import publish_image_variant_jobs
    from app.modules.knowledge.services.guide_index import request_guide_index
    from app.modules.knowledge.services.jobs import publish_jobs, report_backlog
    from app.modules.notifications.services.review_reminders import (
        send_review_reminders,
    )
    from app.modules.service_hours.services.removed_hours import tell_removed_hours

    settings = get_settings()
    sessions = get_session_factory()

    def with_session(work):
        async def step():
            async with sessions() as db:
                await work(db)

        return step

    async def image_variants():
        await publish_image_variant_jobs(sessions, settings, celery_app)

    async def knowledge():
        await publish_jobs(sessions, settings, celery_app)
        await request_guide_index(sessions, settings, celery_app)
        await report_backlog(sessions)

    async def clean_up():
        global _next_cleanup
        if time.monotonic() >= _next_cleanup:
            from app.modules.notifications.services.cleanup import cleanup

            await cleanup(sessions, settings)
            _next_cleanup = time.monotonic() + CLEANUP_INTERVAL_SECONDS

    failed = []
    for name, step in (
        ("announcements", with_session(publish_due)),
        # Attendance first, so newly completed events are flagged before they lock.
        ("event_attendance", with_session(finalize_due_event_attendance)),
        ("event_finalization", with_session(finalize_due_events)),
        ("event_reminders", with_session(send_upcoming_attendance_scan_reminders)),
        ("event_feedback", with_session(invite_event_feedback)),
        ("removed_hours", with_session(tell_removed_hours)),
        ("review_reminders", with_session(send_review_reminders)),
        ("certificates", with_session(reconcile_certificates)),
        ("image_variants", image_variants),
        ("knowledge", knowledge),
        ("cleanup", clean_up),
    ):
        try:
            await step()
        except SoftTimeLimitExceeded:
            raise  # The time left belongs to shutdown, not to another step.
        except Exception as error:  # noqa: BLE001 - Later steps must still run.
            logger.error(
                "maintenance_step_failed step=%s error=%s", name, type(error).__name__
            )
            failed.append(name)
    if failed:
        # Skips the health marker, so a step that keeps failing is noticed.
        raise RuntimeError("Maintenance steps failed")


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
            await redis.set(
                f"{namespace}:{HEALTH_KEYS[queue]}",
                "1",
                ex=HEARTBEAT_SECONDS[queue]
                if queue in HEARTBEAT_SECONDS
                # Maintenance may render PDFs for as long as its lease allows.
                else settings.notifications_reconcile_health_seconds
                + (RUN_LEASE_SECONDS if queue == "maintenance" else 0),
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
                        async with get_session_factory()() as db:
                            issues = await delivery_issues(
                                db,
                                await effective_email_settings(db, settings),
                                current,
                            )
                        await redis.set(
                            f"{namespace}:tick-email-delivery",
                            "failing" if issues & OUTAGES else "healthy",
                            ex=EMAIL_HEARTBEAT_SECONDS,
                        )
                        # Last, so a failed alert cannot hide the state above.
                        async with get_session_factory()() as db:
                            await report_delivery_issues(db, issues, current)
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


async def no_work() -> None:
    """A heartbeat only proves that the worker is consuming its queue."""


@celery_app.task(name="vmis.notifications.email_critical_heartbeat")
def critical_email_heartbeat():
    run(run_scheduled("email_critical", no_work))


@celery_app.task(name="vmis.notifications.email_heartbeat")
def regular_email_heartbeat():
    run(run_scheduled("email", no_work))


async def record_activity(queue: str) -> None:
    """Heartbeats are skipped while a queue has work, so the work counts as well."""
    if queue not in HEARTBEAT_SECONDS or time.monotonic() < _next_heartbeats.get(
        queue, 0
    ):
        return
    settings = get_settings()
    redis = Redis.from_url(
        settings.redis_url.get_secret_value(),
        socket_connect_timeout=2,
        socket_timeout=2,
    )
    try:
        await redis.set(
            f"{settings.notification_namespace}:{HEALTH_KEYS[queue]}",
            "1",
            ex=HEARTBEAT_SECONDS[queue],
        )
        _next_heartbeats[queue] = time.monotonic() + HEARTBEAT_SECONDS[queue] / 6
    except (RedisError, OSError):
        logger.warning("worker_heartbeat_unavailable queue=%s", queue)
    finally:
        await redis.aclose()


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
    bind=True,
)
def deliver_email(self, identifier: str, token: str):
    queue = (self.request.delivery_info or {}).get("routing_key", "")
    try:
        run(record_activity(queue.rpartition(".")[2]))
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
