import uuid
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from celery import Celery
from pydantic import ValidationError

from app.core.config import Settings
from app.modules.notifications.repositories.inbox import read_inbox_rows
from app.modules.notifications.schemas.notification import NotificationSend
from app.modules.notifications.services.email_template import email_html
from app.modules.notifications.services.runtime import (
    app_notification_workers,
    worker_environment,
)
from app.scripts import notification_worker


def data(**values):
    return {
        "type": "events.changed",
        "category": "EVENT",
        "title": "Event update",
        "body": "An update is available",
        "recipient_ids": [str(uuid.uuid4())],
        "idempotency_key": "test-event",
        **values,
    }


def settings(**values):
    return Settings(
        _env_file=None,
        database_url="postgresql+asyncpg://local:local@127.0.0.1/vmis",
        jwt_secret_key="synthetic-key-that-is-at-least-32-characters",
        **values,
    )


@pytest.mark.parametrize(
    "values",
    [
        {"channels": []},
        {"channels": ["IN_APP", "IN_APP"]},
        {"title": "Header\nInjected"},
        {"action_path": "https://evil.test"},
        {"action_path": "//evil.test"},
        {"action_path": "/%5c%5cevil.test"},
        {"action_path": "/dashboard?%74oken=private"},
        {"body": "x" * 10001},
        {"body": "Invalid\x00text"},
        {"body": "Invalid\ud800text"},
        {"user_id": str(uuid.uuid4())},
    ],
)
def test_notification_payload_rejects_unsafe_content(values):
    with pytest.raises(ValidationError):
        NotificationSend(**data(**values))


def test_channel_defaults_and_safe_email_template():
    assert NotificationSend(**data()).channels == ["IN_APP", "EMAIL"]
    html = email_html(
        "<script>bad</script>",
        "Plain <b>text</b>",
        action_url="https://vmis.test/dashboard",
    )
    assert "<script>" not in html and "&lt;script&gt;" in html
    assert "&lt;b&gt;text&lt;/b&gt;" in html
    assert "Bhutan Youth Development Fund" in html


def test_standalone_beat_passes_schedule_to_celery(monkeypatch):
    app = Celery("test-notifications")
    beat = MagicMock()
    schedule = "test-state/celerybeat-schedule"
    monkeypatch.setattr(app, "Beat", beat)
    monkeypatch.setattr(notification_worker, "celery_app", app)
    monkeypatch.setattr(notification_worker, "get_settings", settings)
    monkeypatch.setattr(
        "sys.argv", ["notification_worker", "--beat", "--schedule", schedule]
    )

    notification_worker.main()

    assert beat.call_args.kwargs["schedule"] == schedule
    beat.return_value.run.assert_called_once_with()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "values",
    [
        {"notifications_enabled": False},
        {"notifications_worker_in_app": False},
        {"app_env": "test"},
    ],
)
async def test_disabled_runtime_starts_no_processes(monkeypatch, values):
    spawn = MagicMock(side_effect=AssertionError("No child should start"))
    monkeypatch.setattr(
        "app.modules.notifications.services.runtime.subprocess.Popen", spawn
    )
    async with app_notification_workers(settings(**values)):
        pass
    spawn.assert_not_called()


@pytest.mark.asyncio
async def test_managed_celery_child_lifecycle_and_secret_environment(monkeypatch):
    process = MagicMock()
    process.poll.return_value = None
    spawn = MagicMock(return_value=process)
    started = []

    async def schedule(stop, configured):
        started.append(True)
        await stop.wait()

    monkeypatch.setattr(
        "app.modules.notifications.services.runtime.subprocess.Popen", spawn
    )
    monkeypatch.setattr("app.modules.notifications.services.runtime.schedule", schedule)
    configured = settings(
        app_env="development",
        notifications_worker_in_app=True,
        notifications_enabled=True,
    )
    async with app_notification_workers(configured):
        import asyncio

        await asyncio.sleep(0)
        assert started
    assert spawn.call_count == 6
    namespace = configured.notification_namespace
    queues = [
        call.args[0][call.args[0].index("--queues") + 1]
        for call in spawn.call_args_list
    ]
    assert f"{namespace}.audit_ingest,{namespace}.audit" in queues
    assert f"{namespace}.maintenance,{namespace}.files" in queues
    assert f"{namespace}.knowledge" in queues
    assert "app.scripts.managed_notification_worker" in spawn.call_args.args[0]
    assert "--pool=solo" in spawn.call_args.args[0]
    assert process.terminate.call_count == 6
    assert worker_environment(configured)["NOTIFICATIONS_WORKER_IN_APP"] == "false"


@pytest.mark.asyncio
async def test_legacy_event_report_links_are_resolved_in_one_batch():
    report_id, event_id = uuid.uuid4(), uuid.uuid4()
    db = MagicMock()
    db.execute = AsyncMock()
    db.execute.return_value = MagicMock()
    db.execute.return_value.all.return_value = [(report_id, event_id)]
    old_path = "/dashboard/reports/documents"
    rows = [
        SimpleNamespace(
            id=uuid.uuid4(),
            message_id=uuid.uuid4(),
            read_at=None,
            created_at=datetime.now(UTC),
            message=SimpleNamespace(
                **data(
                    type=kind,
                    action_path=old_path,
                    idempotency_key=f"event-report:{report_id}:{action}:timestamp",
                )
            ),
        )
        for kind, action in [
            ("EVENT_REPORT_WITHDRAW", "withdraw"),
            ("EVENT_REPORT_RESUBMIT", "resubmit"),
            ("PERIODIC_REPORT", "resubmit"),
        ]
    ]
    items = await read_inbox_rows(db, rows)
    target = f"/dashboard/events/{event_id}?tab=report"
    assert [item.action_path for item in items] == [target, target, old_path]
    db.execute.assert_awaited_once()
    assert all(row.message.action_path == old_path for row in rows)
