"""Compatibility and API lifespan checks after the Celery migration."""

from app.modules.emails.services.runtime import app_email_worker
from app.modules.notifications.services.runtime import app_notification_workers


def test_legacy_runtime_import_uses_celery_supervisor():
    assert app_email_worker is app_notification_workers
