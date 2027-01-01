"""Bounded reconciliation scheduling shared by Beat and the development API."""

from celery import Celery
from celery.beat import PersistentScheduler, ScheduleEntry
from redis import Redis

from app.core.config import Settings, get_settings

TICK_TASK = "vmis.notifications.tick"
MAINTENANCE_TASK = "vmis.notifications.maintenance"
AUDIT_CLEANUP_TASK = "vmis.audit.cleanup"
AUDIT_INGEST_TASK = "vmis.audit.ingest"
# Email and document work is published separately; these only prove that each worker is consuming.
CRITICAL_EMAIL_HEARTBEAT = "vmis.notifications.email_critical_heartbeat"
REGULAR_EMAIL_HEARTBEAT = "vmis.notifications.email_heartbeat"
KNOWLEDGE_HEARTBEAT = "vmis.knowledge.heartbeat"
SCHEDULED_QUEUES = {
    TICK_TASK: "notifications",
    MAINTENANCE_TASK: "maintenance",
    AUDIT_CLEANUP_TASK: "audit",
    AUDIT_INGEST_TASK: "audit_ingest",
    CRITICAL_EMAIL_HEARTBEAT: "email_critical",
    REGULAR_EMAIL_HEARTBEAT: "email",
    KNOWLEDGE_HEARTBEAT: "knowledge",
}
TICK_EXPIRES_SECONDS = 10
RUN_LEASE_SECONDS = 330  # Longer than the Celery hard limit.


def scheduler_redis(settings: Settings) -> Redis:
    return Redis.from_url(
        settings.redis_url.get_secret_value(),
        socket_connect_timeout=2,
        socket_timeout=2,
    )


def enqueue_tick(
    redis: Redis, celery: Celery, settings: Settings, task: str = TICK_TASK
) -> bool:
    """Queue one reconciliation unless one is already waiting or running.

    Expired Celery messages stay in Redis until a worker reads them, so the queue
    length check is what bounds memory while workers are down. The marker is
    cleared by a successful tick and otherwise expires.
    """
    namespace = settings.notification_namespace
    queue = SCHEDULED_QUEUES[task]
    if redis.exists(f"{namespace}:{queue}:running") or redis.llen(
        f"{namespace}:celery:{namespace}.{queue}"
    ):
        return False
    if not redis.set(
        f"{namespace}:{queue}:scheduled", "1", nx=True, ex=TICK_EXPIRES_SECONDS
    ):
        return False
    celery.send_task(task, expires=TICK_EXPIRES_SECONDS)
    return True


class BoundedScheduler(PersistentScheduler):
    """Persistent Beat scheduler that never accumulates reconciliation tasks."""

    _redis: Redis | None = None

    def apply_async(
        self,
        entry: ScheduleEntry,
        producer: object = None,
        advance: bool = True,
        **kwargs: object,
    ) -> object:
        if entry.task not in SCHEDULED_QUEUES:
            return super().apply_async(
                entry, producer=producer, advance=advance, **kwargs
            )
        if advance:
            self.reserve(entry)
        settings = get_settings()
        if self._redis is None:
            self._redis = scheduler_redis(settings)
        enqueue_tick(self._redis, self.app, settings, entry.task)
        return None
