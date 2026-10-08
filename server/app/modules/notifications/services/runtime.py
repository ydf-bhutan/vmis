"""Development supervisor: Celery children share API lifecycle; production separates them."""

import asyncio
import json
import logging
import os
import subprocess
import sys
from contextlib import asynccontextmanager
from pathlib import Path

from pydantic import SecretStr
from redis.asyncio import Redis
from sqlalchemy.engine import make_url
from starlette.concurrency import run_in_threadpool

from app.core.config import Settings

logger = logging.getLogger("vmis.notifications")


def worker_environment(settings: Settings):
    result = os.environ.copy()
    for key, value in settings.model_dump().items():
        if value is None:
            result.pop(key.upper(), None)
            continue
        if isinstance(value, SecretStr):
            value = value.get_secret_value()
        result[key.upper()] = (
            json.dumps(value) if isinstance(value, (bool, list, dict)) else str(value)
        )
    result["NOTIFICATIONS_WORKER_IN_APP"] = "false"
    result["VMIS_MANAGED_PARENT_PID"] = str(os.getpid())
    return result


async def schedule(stop: asyncio.Event, settings: Settings):
    from app.integrations.celery import celery_app

    redis = Redis.from_url(
        settings.redis_url.get_secret_value(),
        socket_connect_timeout=2,
        socket_timeout=2,
    )
    key = f"{settings.notification_namespace}:tick-scheduled"
    try:
        while not stop.is_set():
            try:
                # Bound queued reconciliation tasks if workers are temporarily unavailable.
                if await redis.set(key, "1", nx=True, ex=10):
                    await run_in_threadpool(
                        celery_app.send_task, "vmis.notifications.tick", expires=10
                    )
            except Exception:  # noqa: BLE001 - Broker outages must not interrupt durable API transactions.
                logger.warning("notification_broker_unavailable")
            try:
                await asyncio.wait_for(stop.wait(), settings.notifications_poll_seconds)
            except TimeoutError:
                pass
    finally:
        await redis.aclose()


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
    processes = []
    try:
        groups = [f"{settings.notification_namespace}.notifications"]
        if settings.email_enabled:
            groups.append(
                f"{settings.notification_namespace}.email_critical,{settings.notification_namespace}.email"
            )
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
            creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
            processes.append(
                await run_in_threadpool(
                    subprocess.Popen,
                    args,
                    cwd=root,
                    env=env,
                    creationflags=creationflags,
                )
            )
        stop = asyncio.Event()
        task = asyncio.create_task(
            schedule(stop, settings), name="vmis-notification-scheduler"
        )
        logger.info("notification_celery_children_started")
        try:
            yield
        finally:
            stop.set()
            await task
    finally:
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
