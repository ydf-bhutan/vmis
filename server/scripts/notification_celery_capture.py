"""Opt-in synthetic transport for the standalone live Celery validation worker only."""
import os
import uuid
from pathlib import Path

from sqlalchemy.engine import make_url

from app.core.config import get_settings
from app.modules.notifications import tasks

configured = get_settings()
database = make_url(configured.database_url)
if configured.app_env != "test" or database.host not in {"localhost", "127.0.0.1"} or database.database != "vmis_notifications_validation":
    raise RuntimeError("Capture transport is restricted to the local notification validation database")
root = Path(__file__).resolve().parents[1] / "tmp" / "notification-celery"
directory = Path(os.environ["NOTIFICATION_CAPTURE_DIR"]).resolve()
if not directory.is_relative_to(root.resolve()):
    raise RuntimeError("Capture output must remain inside the ignored validation directory")
directory.mkdir(parents=True, exist_ok=True)


class CaptureTransport:
    def __init__(self, settings):
        pass

    async def send(self, message):
        directory.joinpath(uuid.uuid4().hex + ".eml").write_bytes(message.as_bytes())

    async def close(self):
        pass


tasks.SMTPTransport = CaptureTransport
