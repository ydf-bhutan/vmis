"""Run independently of Uvicorn: uv run python -m app.scripts.email_worker."""

import argparse
import asyncio
import json
import signal

from app.core.config import get_settings
from app.db.session import get_session_factory
from app.integrations.email import SMTPTransport
from app.modules.emails.services.logging import configure_email_logging
from app.modules.emails.services.worker import EmailWorker


async def run(once: bool):
    settings = get_settings()
    if not settings.email_enabled:
        raise SystemExit(
            "Set EMAIL_ENABLED=true and configure Google SMTP before starting the worker"
        )
    transport = SMTPTransport(settings)
    worker = EmailWorker(get_session_factory(), settings, transport)
    if once:
        try:
            print(json.dumps(await worker.tick()))
        finally:
            await transport.close()
        return
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()

    def shutdown(signum, frame):
        loop.call_soon_threadsafe(stop.set)

    signal.signal(signal.SIGINT, shutdown)
    signal.signal(signal.SIGTERM, shutdown)
    await worker.run(stop)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Durable VMIS Google SMTP delivery worker"
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Dispatch one batch and attempt at most EMAIL_WORKER_CONCURRENCY jobs, then exit",
    )
    configure_email_logging()
    asyncio.run(run(parser.parse_args().once))
