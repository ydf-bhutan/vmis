"""Bounded reconciliation scheduling shared by Beat and the development API."""

from celery import Celery
from celery.beat import PersistentScheduler, ScheduleEntry
from redis import Redis

from app.core.config import Settings, get_settings

TICK_TASK = "vmis.notifications.tick"
TICK_EXPIRES_SECONDS = 10


def scheduler_redis(settings: Settings) -> Redis:
    return Redis.from_url(
        settings.redis_url.get_secret_value(),
        socket_connect_timeout=2,
        socket_timeout=2,
    )


def enqueue_tick(redis: Redis, celery: Celery, settings: Settings) -> bool:
    """Queue one reconciliation unless one is already waiting or running.

    Expired Celery messages stay in Redis until a worker reads them, so the queue
    length check is what bounds memory while workers are down. The marker is
    cleared by a successful tick and otherwise expires.
    """
    namespace = settings.notification_namespace
    if redis.llen(f"{namespace}:celery:{namespace}.notifications"):
        return False
    if not redis.set(
        f"{namespace}:tick-scheduled", "1", nx=True, ex=TICK_EXPIRES_SECONDS
    ):
        return False
    celery.send_task(TICK_TASK, expires=TICK_EXPIRES_SECONDS)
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
        if entry.task != TICK_TASK:
            return super().apply_async(
                entry, producer=producer, advance=advance, **kwargs
            )
        if advance:
            self.reserve(entry)
        settings = get_settings()
        if self._redis is None:
            self._redis = scheduler_redis(settings)
        enqueue_tick(self._redis, self.app, settings)
        return None
