"""Regressions for failures that only appear after the API has run for a while."""

import asyncio
import uuid
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest
from celery.beat import ScheduleEntry
from celery.exceptions import SoftTimeLimitExceeded

from app.core.config import Settings
from app.core.rate_limit_policies import Budget
from app.integrations.celery import celery_app
from app.modules.notifications import tasks
from app.modules.notifications.services import realtime, runtime, scheduler


def settings(**values):
    return Settings(
        _env_file=None,
        database_url="postgresql+asyncpg://local:local@127.0.0.1/vmis",
        jwt_secret_key="synthetic-key-that-is-at-least-32-characters",
        **values,
    )


class BrokerRedis:
    """Only the commands the scheduler uses."""

    def __init__(self):
        self.waiting = 0
        self.marker = False
        self.running = False

    def exists(self, key):
        assert key == "vmis:notifications:running"
        return self.running

    def llen(self, key):
        assert key == "vmis:celery:vmis.notifications"
        return self.waiting

    def set(self, key, value, *, nx, ex):
        assert key == "vmis:notifications:scheduled" and nx and ex > 0
        if self.marker:
            return None
        self.marker = True
        return True


def test_managed_child_loads_the_same_settings(monkeypatch):
    configured = settings(
        rate_limit_hmac_key="synthetic-limiter-key-of-at-least-32-characters",
        rate_limit_budgets={"upload": Budget(rate=90, window=60, burst=30)},
        certificate_signing_trusted_public_keys_pem=["synthetic"],
    )
    for key, value in runtime.worker_environment(configured).items():
        monkeypatch.setenv(key, value)

    child = Settings(_env_file=None)

    assert child.notifications_worker_in_app is False
    assert child == configured.model_copy(update={"notifications_worker_in_app": False})


def test_stopped_worker_cannot_grow_the_queue():
    redis, celery = BrokerRedis(), MagicMock()

    def publish(*args, **kwargs):
        assert kwargs["expires"]
        redis.waiting += 1

    celery.send_task.side_effect = publish
    for _ in range(1000):
        scheduler.enqueue_tick(redis, celery, settings())
        redis.marker = False  # The marker expires while no worker is running.
    assert redis.waiting == 1

    redis.waiting = 0
    assert scheduler.enqueue_tick(redis, celery, settings())


def test_running_tick_is_not_duplicated():
    redis, celery = BrokerRedis(), MagicMock()
    redis.running = True
    assert not scheduler.enqueue_tick(redis, celery, settings())
    celery.send_task.assert_not_called()


def test_beat_uses_the_bounded_scheduler(monkeypatch, tmp_path):
    enqueue = MagicMock(return_value=True)
    monkeypatch.setattr(scheduler, "enqueue_tick", enqueue)
    monkeypatch.setattr(scheduler, "scheduler_redis", MagicMock())
    beat = celery_app.Beat(schedule=str(tmp_path / "schedule"))
    assert beat.scheduler_cls == celery_app.conf.beat_scheduler
    instance = scheduler.BoundedScheduler(
        app=celery_app, schedule_filename=str(tmp_path / "schedule"), lazy=True
    )
    entry = ScheduleEntry(
        name="notification-reconcile",
        task=scheduler.TICK_TASK,
        schedule=2,
        app=celery_app,
    )
    instance.apply_entry(entry)
    enqueue.assert_called_once()


def test_tick_does_not_multiply_through_retries():
    assert not hasattr(tasks.notification_tick, "autoretry_for")


def test_every_scheduled_task_reaches_the_queue_it_reports_on():
    scheduled = {entry["task"] for entry in celery_app.conf.beat_schedule.values()}
    for task, queue in scheduler.SCHEDULED_QUEUES.items():
        assert task in scheduled
        assert queue in tasks.HEALTH_KEYS
    routes = celery_app.conf.task_routes
    for task, queue in {
        scheduler.CRITICAL_EMAIL_HEARTBEAT: "email_critical",
        scheduler.REGULAR_EMAIL_HEARTBEAT: "email",
    }.items():
        assert scheduler.SCHEDULED_QUEUES[task] == queue
        assert routes[task]["queue"].rpartition(".")[2] == queue


@pytest.mark.asyncio
async def test_a_busy_email_worker_still_reports_that_it_is_alive(monkeypatch):
    client = MagicMock(set=AsyncMock(), aclose=AsyncMock())
    monkeypatch.setattr(tasks.Redis, "from_url", lambda *a, **k: client)
    monkeypatch.setattr(tasks, "get_settings", settings)
    monkeypatch.setattr(tasks, "_next_heartbeat", 0.0)
    await tasks.record_email_activity("notifications")
    client.set.assert_not_called()
    await tasks.record_email_activity("email_critical")
    await tasks.record_email_activity("email_critical")
    client.set.assert_awaited_once_with(
        "vmis:tick-email-critical-healthy", "1", ex=tasks.EMAIL_HEARTBEAT_SECONDS
    )


def test_exited_worker_is_restarted_with_backoff(monkeypatch):
    clock = [100.0]
    monkeypatch.setattr(runtime.time, "monotonic", lambda: clock[0])
    spawn = MagicMock(side_effect=lambda *a, **k: MagicMock(poll=lambda: 1))
    monkeypatch.setattr(runtime.subprocess, "Popen", spawn)
    worker = runtime.ManagedWorker(["worker"], Path(), {})
    worker.start()

    worker.check()
    assert worker.process is None
    worker.check()
    assert spawn.call_count == 1
    clock[0] += 2
    worker.check()
    assert spawn.call_count == 2

    for _ in range(20):
        worker.check()
        clock[0] += 60
        worker.check()
    assert worker.delay <= runtime.WORKER_RESTART_MAX_SECONDS


@pytest.mark.asyncio
async def test_clients_refresh_after_realtime_reconnect(monkeypatch):
    hub = realtime.NotificationHub()
    attempts = []

    class PubSub:
        async def __aenter__(self):
            attempts.append(True)
            if len(attempts) == 1:
                raise ConnectionError("synthetic outage")
            return self

        async def __aexit__(self, *args):
            return None

        subscribe = unsubscribe = AsyncMock()

        async def get_message(self, **kwargs):
            await sleep(0)

    sleep = asyncio.sleep
    monkeypatch.setattr(realtime.asyncio, "sleep", lambda seconds: sleep(0))
    client = MagicMock(pubsub=PubSub, aclose=AsyncMock())
    monkeypatch.setattr(realtime.Redis, "from_url", lambda *a, **k: client)
    queue = await hub.attach(uuid.uuid4())
    try:
        assert await asyncio.wait_for(queue.get(), 1) == "changed"
        await sleep(0.01)
        assert queue.empty()
    finally:
        await hub.close()


@pytest.fixture
def maintenance_steps(monkeypatch):
    """Replace each step with a recorder; tests choose which one fails."""
    ran, errors = [], {}

    def step(name):
        async def run(*args, **kwargs):
            ran.append(name)
            if name in errors:
                raise errors[name]

        return run

    for path in (
        "announcements.services.announcements.publish_due",
        "events.services.events.finalize_due_event_attendance",
        "events.services.settings.finalize_due_events",
        "events.services.reminders.send_upcoming_attendance_scan_reminders",
        "events.services.reminders.invite_event_feedback",
        "notifications.services.review_reminders.send_review_reminders",
        "events.services.certificate_generation.reconcile_certificates",
        "files.services.image_variants.publish_image_variant_jobs",
        "notifications.services.cleanup.cleanup",
    ):
        monkeypatch.setattr(f"app.modules.{path}", step(path.rpartition(".")[2]))
    monkeypatch.setattr(tasks, "get_settings", settings)
    monkeypatch.setattr(tasks, "get_session_factory", lambda: MagicMock())
    monkeypatch.setattr(tasks, "_next_cleanup", 0.0)
    return ran, errors


@pytest.mark.asyncio
async def test_one_broken_maintenance_step_does_not_stop_the_others(
    maintenance_steps, caplog
):
    ran, errors = maintenance_steps
    errors["send_upcoming_attendance_scan_reminders"] = ValueError("private title")
    with pytest.raises(RuntimeError):
        await tasks.maintenance()
    assert len(ran) == 9 and ran[-1] == "cleanup"
    assert "step=event_reminders error=ValueError" in caplog.text
    assert "private title" not in caplog.text

    errors.clear()
    await tasks.maintenance()


@pytest.mark.asyncio
async def test_maintenance_stops_when_its_time_is_up(maintenance_steps):
    ran, errors = maintenance_steps
    errors["publish_due"] = SoftTimeLimitExceeded()
    with pytest.raises(SoftTimeLimitExceeded):
        await tasks.maintenance()
    assert ran == ["publish_due"]


@pytest.mark.asyncio
async def test_a_failed_alert_does_not_hide_the_outage(monkeypatch):
    lock = MagicMock(acquire=AsyncMock(return_value=True), release=AsyncMock())
    client = MagicMock(
        lock=MagicMock(return_value=lock),
        set=AsyncMock(return_value=True),
        delete=AsyncMock(),
        aclose=AsyncMock(),
    )
    monkeypatch.setattr(tasks.Redis, "from_url", lambda *a, **k: client)
    monkeypatch.setattr(
        tasks, "get_settings", lambda: settings(notifications_enabled=True)
    )
    monkeypatch.setattr(tasks, "get_session_factory", lambda: MagicMock())
    monkeypatch.setattr(tasks, "oldest_ready_critical", AsyncMock(return_value=None))
    monkeypatch.setattr(tasks, "effective_email_settings", AsyncMock())
    monkeypatch.setattr(tasks, "delivery_issues", AsyncMock(return_value={"paused"}))
    alert = AsyncMock(side_effect=RuntimeError)
    monkeypatch.setattr(tasks, "report_delivery_issues", alert)
    await tasks.run_scheduled("notifications", AsyncMock())
    alert.assert_awaited_once()
    client.set.assert_any_await(
        "vmis:tick-email-delivery", "failing", ex=tasks.EMAIL_HEARTBEAT_SECONDS
    )
