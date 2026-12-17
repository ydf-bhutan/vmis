"""Standalone Celery worker; same task registry as managed development children."""

import argparse
import os

from app.core.config import get_settings
from app.integrations.celery import celery_app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--once", action="store_true", help="Submit one reconciliation task and exit"
    )
    parser.add_argument("--email-only", action="store_true")
    parser.add_argument(
        "--beat", action="store_true", help="Run the standalone scheduler"
    )
    parser.add_argument("--schedule", help="Writable Beat schedule file path")
    args = parser.parse_args()
    settings = get_settings()
    if args.once:
        celery_app.send_task("vmis.notifications.tick")
        print("One durable reconciliation task submitted to Celery")
        return
    if args.beat:
        options = ["beat", "--loglevel=WARNING"]
        if args.schedule:
            options.extend(["--schedule", args.schedule])
        celery_app.start(options)
        return
    prefix = settings.notification_namespace
    queues = f"{prefix}.email_critical,{prefix}.email"
    if not args.email_only:
        queues += f",{prefix}.notifications,{prefix}.files"
    celery_app.worker_main(
        [
            "worker",
            "--loglevel=INFO",
            "--pool=solo" if os.name == "nt" else "--pool=prefork",
            f"--concurrency={1 if os.name == 'nt' else settings.celery_worker_concurrency}",
            f"--queues={queues}",
        ]
    )


if __name__ == "__main__":
    main()
