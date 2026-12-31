"""Standalone Celery worker; same task registry as managed development children."""

import argparse
import os

from app.core.config import get_settings
from app.integrations.celery import celery_app

QUEUE_GROUPS = {
    "dispatch": ("notifications",),
    "maintenance": ("maintenance", "files"),
    "audit": ("audit_ingest", "audit"),
    "critical": ("email_critical",),
    "regular": ("email",),
    # Its own process: a long document must not delay email or maintenance.
    "knowledge": ("knowledge",),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--once",
        action="store_true",
        help="Submit reconciliation and maintenance tasks and exit",
    )
    parser.add_argument("--email-only", action="store_true")
    parser.add_argument("--queue-group", choices=QUEUE_GROUPS)
    parser.add_argument(
        "--beat", action="store_true", help="Run the standalone scheduler"
    )
    parser.add_argument("--schedule", help="Writable Beat schedule file path")
    args = parser.parse_args()
    settings = get_settings()
    if args.once:
        celery_app.send_task("vmis.notifications.tick")
        celery_app.send_task("vmis.notifications.maintenance")
        print("Notification reconciliation and maintenance tasks submitted to Celery")
        return
    if args.beat:
        options = ["beat", "--loglevel=WARNING"]
        if args.schedule:
            options.extend(["--schedule", args.schedule])
        celery_app.start(options)
        return
    prefix = settings.notification_namespace
    if args.queue_group:
        selected = QUEUE_GROUPS[args.queue_group]
    elif args.email_only:
        selected = ("email_critical", "email")
    else:
        selected = tuple(queue for group in QUEUE_GROUPS.values() for queue in group)
    queues = ",".join(f"{prefix}.{queue}" for queue in selected)
    celery_app.worker_main(
        [
            "worker",
            "--loglevel=INFO",
            "--pool=solo" if os.name == "nt" else "--pool=prefork",
            f"--concurrency={1 if os.name == 'nt' or args.queue_group == 'knowledge' else settings.celery_worker_concurrency}",
            f"--queues={queues}",
        ]
    )


if __name__ == "__main__":
    main()
