"""Compatibility import; managed application workers now use Celery."""

from app.modules.notifications.services.runtime import (
    app_notification_workers as app_email_worker,
)

__all__ = ["app_email_worker"]
