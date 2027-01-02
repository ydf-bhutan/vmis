"""Development supervisor: Celery children share API lifecycle; production separates them."""

import asyncio
import json
import logging
import os
import subprocess
import sys
import time
from contextlib import asynccontextmanager
from pathlib import Path

from pydantic import SecretStr
from sqlalchemy.engine import make_url
from starlette.concurrency import run_in_threadpool

from app.core.config import Settings
from app.modules.notifications.services.scheduler import (
    SCHEDULED_QUEUES,
    enqueue_tick,
    scheduler_redis,
)

logger = logging.getLogger("vmis.notifications")
WORKER_CHECK_SECONDS = 2
WORKER_RESTART_MAX_SECONDS = 60
WORKER_STABLE_SECONDS = 60


def worker_environment(settings: Settings):
    result = os.environ.copy()
    for key, value in settings.model_dump().items():
        if value is None:
            result.pop(key.upper(), None)
            continue
        if isinstance(value, SecretStr):
            value = value.get_secret_value()
        elif isinstance(value, (set, frozenset)):
            value = sorted(value)
        result[key.upper()] = (
            json.dumps(value) if isinstance(value, (bool, list, dict)) else str(value)
        )
    result["NOTIFICATIONS_WORKER_IN_APP"] = "false"
    result["VMIS_MANAGED_PARENT_PID"] = str(os.getpid())
    return result


async def schedule(stop: asyncio.Event, settings: Settings):
    from app.integrations.celery import celery_app

    redis = scheduler_redis(settings)
    try:
        while not stop.is_set():
            try:
                for task in SCHEDULED_QUEUES:
                    await run_in_threadpool(
                        enqueue_tick, redis, celery_app, settings, task
                    )
            except Exception:  # noqa: BLE001 - Broker outages must not interrupt durable API transactions.
                logger.warning("notification_broker_unavailable")
            try:
                await asyncio.wait_for(stop.wait(), settings.notifications_poll_seconds)
            except TimeoutError:
                pass
    finally:
        redis.close()


class ManagedWorker:
    """Restart one development child when it exits, with bounded backoff."""

    def __init__(self, args: list[str], root: Path, env: dict[str, str]) -> None:
        self.args, self.root, self.env = args, root, env
        self.process: subprocess.Popen[bytes] | None = None
        self.started_at = self.restart_at = 0.0
        self.delay = WORKER_CHECK_SECONDS

    def start(self) -> None:
        flags = 0
        if sys.platform == "win32":
            flags = subprocess.CREATE_NO_WINDOW
        self.started_at = time.monotonic()
        self.process = subprocess.Popen(
            self.args,
            cwd=self.root,
            env=self.env,
            creationflags=flags,
        )

    def check(self) -> None:
        current = time.monotonic()
        if self.process is not None:
            code = self.process.poll()
            if code is None:
                return
            if current - self.started_at >= WORKER_STABLE_SECONDS:
                self.delay = WORKER_CHECK_SECONDS
            logger.error(
                "notification_worker_exited code=%s restart_in=%ss", code, self.delay
            )
            self.process = None
            self.restart_at = current + self.delay
            self.delay = min(self.delay * 2, WORKER_RESTART_MAX_SECONDS)
        elif current >= self.restart_at:
            try:
                self.start()
            except OSError:
                logger.error("notification_worker_restart_failed")
                self.restart_at = current + self.delay


async def supervise(stop: asyncio.Event, workers: list[ManagedWorker]) -> None:
    while not stop.is_set():
        for worker in workers:
            await run_in_threadpool(worker.check)
        try:
            await asyncio.wait_for(stop.wait(), WORKER_CHECK_SECONDS)
        except TimeoutError:
            pass


async def stop_background_tasks(
    stop: asyncio.Event, tasks: tuple[asyncio.Task[None], ...]
) -> None:
    """Stop scheduler/supervisor without surfacing shutdown cancellation as an error.

    Server shutdown (Ctrl+C, reload) may cancel these tasks before they observe
    ``stop``; their ``CancelledError`` is expected and must not escape the lifespan.
    """
    stop.set()
    try:
        await asyncio.wait(tasks, timeout=WORKER_CHECK_SECONDS + 3)
    finally:
        for task in tasks:
            task.cancel()
        results = await asyncio.gather(*tasks, return_exceptions=True)
    for task, result in zip(tasks, results, strict=True):
        if isinstance(result, Exception):
            logger.error(
                "notification_background_task_failed task=%s",
                task.get_name(),
                exc_info=result,
            )


@asynccontextmanager
async def app_notification_workers(settings: Settings):
    database = make_url(settings.database_url).database or ""
    if (
        not settings.notifications_enabled
        or not settings.notifications_worker_in_app
        or settings.app_env == "test"
        or (
            ("test" in database or "validation" in database)
            and os.environ.get("NOTIFICATION_TEST_ALLOW_WORKER") != "true"
        )
    ):
        try:
            yield
        finally:
            from app.modules.notifications.services.realtime import hub

            await hub.close()
        return
    if settings.app_env != "development":
        raise RuntimeError("Use separate Celery workers and Beat outside development")
    env = worker_environment(settings)
    root = Path(__file__).resolve().parents[4]
    workers: list[ManagedWorker] = []
    try:
        groups = [
            f"{settings.notification_namespace}.notifications",
            f"{settings.notification_namespace}.maintenance,{settings.notification_namespace}.files",
            f"{settings.notification_namespace}.audit_ingest,{settings.notification_namespace}.audit",
            f"{settings.notification_namespace}.email_critical",
            f"{settings.notification_namespace}.email",
            f"{settings.notification_namespace}.knowledge",
        ]
        for index, queues in enumerate(groups):
            args = [
                sys.executable,
                "-m",
                "app.scripts.managed_notification_worker",
                "worker",
                "--loglevel=WARNING",
                "--pool=solo",
                "--concurrency=1",
                "--without-mingle",
                "--without-gossip",
                "--queues",
                queues,
                "--hostname",
                f"vmis-dev-{os.getpid()}-{index}@%h",
            ]
            worker = ManagedWorker(args, root, env)
            await run_in_threadpool(worker.start)
            workers.append(worker)
        stop = asyncio.Event()
        task = asyncio.create_task(
            schedule(stop, settings), name="vmis-notification-scheduler"
        )
        supervisor = asyncio.create_task(
            supervise(stop, workers), name="vmis-notification-supervisor"
        )
        logger.info("notification_celery_children_started")
        try:
            yield
        finally:
            await stop_background_tasks(stop, (task, supervisor))
    finally:
        processes = [worker.process for worker in workers if worker.process]
        for process in processes:
            if process.poll() is None:
                process.terminate()
        for process in processes:
            try:
                await run_in_threadpool(
                    process.wait, timeout=settings.email_smtp_timeout_seconds + 10
                )
            except subprocess.TimeoutExpired:
                process.kill()
                await run_in_threadpool(process.wait)
        logger.info("notification_celery_children_stopped")
        from app.modules.notifications.services.realtime import hub

        await hub.close()
