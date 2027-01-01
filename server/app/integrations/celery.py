"""Shared Celery app: durable database IDs only; broker/results never contain mail."""

from celery import Celery
from kombu import Queue

from app.core.config import get_settings

settings = get_settings()
prefix = settings.notification_namespace
celery_app = Celery(
    "vmis",
    broker=settings.redis_url.get_secret_value(),
    include=[
        "app.modules.audit.tasks",
        "app.modules.notifications.tasks",
        "app.modules.files.tasks",
        "app.modules.knowledge.tasks",
    ],
)
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    task_ignore_result=True,
    task_store_errors_even_if_ignored=False,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    # Recycle prefork children so slow library leaks cannot accumulate for months.
    worker_max_tasks_per_child=1000,
    worker_send_task_events=False,
    broker_connection_retry_on_startup=True,
    broker_connection_timeout=3,
    broker_transport_options={
        "visibility_timeout": 1800,
        "global_keyprefix": f"{prefix}:celery:",
    },
    task_default_queue=f"{prefix}.notifications",
    task_queues=[
        Queue(f"{prefix}.notifications"),
        Queue(f"{prefix}.email_critical"),
        Queue(f"{prefix}.email"),
        Queue(f"{prefix}.files"),
        Queue(f"{prefix}.knowledge"),
        Queue(f"{prefix}.maintenance"),
        Queue(f"{prefix}.audit"),
        Queue(f"{prefix}.audit_ingest"),
    ],
    task_routes={
        "vmis.audit.cleanup": {"queue": f"{prefix}.audit"},
        "vmis.audit.ingest": {"queue": f"{prefix}.audit_ingest"},
        "vmis.notifications.tick": {"queue": f"{prefix}.notifications"},
        "vmis.notifications.maintenance": {"queue": f"{prefix}.maintenance"},
        "vmis.notifications.email_critical_heartbeat": {
            "queue": f"{prefix}.email_critical"
        },
        "vmis.notifications.email_heartbeat": {"queue": f"{prefix}.email"},
        "vmis.files.*": {"queue": f"{prefix}.files"},
        "vmis.knowledge.*": {"queue": f"{prefix}.knowledge"},
    },
    task_time_limit=300,
    task_soft_time_limit=270,
    enable_utc=True,
    timezone="UTC",
    beat_scheduler="app.modules.notifications.services.scheduler:BoundedScheduler",
    beat_schedule={
        "audit-log-cleanup": {"task": "vmis.audit.cleanup", "schedule": 60},
        "audit-log-ingestion": {"task": "vmis.audit.ingest", "schedule": 5},
        "critical-email-heartbeat": {
            "task": "vmis.notifications.email_critical_heartbeat",
            "schedule": 15,
        },
        "regular-email-heartbeat": {
            "task": "vmis.notifications.email_heartbeat",
            "schedule": 15,
        },
        "knowledge-heartbeat": {
            "task": "vmis.knowledge.heartbeat",
            "schedule": 60,
        },
        "notification-reconcile": {
            "task": "vmis.notifications.tick",
            "schedule": settings.notifications_poll_seconds,
        },
        "notification-maintenance": {
            "task": "vmis.notifications.maintenance",
            "schedule": settings.notifications_poll_seconds,
        },
    },
    worker_hijack_root_logger=False,
)
