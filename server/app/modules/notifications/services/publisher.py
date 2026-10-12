"""Publish recoverable ID/token jobs with bounded in-flight pressure."""

import uuid
from datetime import timedelta

from redis.asyncio import Redis
from sqlalchemy import func, or_, select, update

from app.core.config import Settings
from app.modules.emails.models import EmailJob
from app.modules.notifications.models import NotificationReceipt
from app.modules.onboarding.services.common import now


async def publish_email_jobs(sessions, settings: Settings, celery) -> int:
    if not settings.email_enabled:
        return 0
    current = now()
    async with sessions() as db:
        # All publishers share a short reservation lock; no network operation occurs here.
        await db.execute(select(func.pg_advisory_xact_lock(90721021)))
        inflight = await db.scalar(
            select(func.count())
            .select_from(EmailJob)
            .where(EmailJob.broker_lease_until > current)
        )
        capacity = max(0, settings.notification_max_inflight - (inflight or 0))
        rows = list(
            await db.scalars(
                select(EmailJob)
                .where(
                    or_(
                        EmailJob.status == "PENDING",
                        (EmailJob.status == "PROCESSING")
                        & (EmailJob.lease_expires_at <= current),
                    ),
                    EmailJob.available_at <= current,
                    or_(
                        EmailJob.broker_lease_until.is_(None),
                        EmailJob.broker_lease_until <= current,
                    ),
                )
                .order_by(EmailJob.priority.desc(), EmailJob.available_at, EmailJob.id)
                .limit(min(capacity, settings.notification_batch_size))
                .with_for_update(skip_locked=True)
            )
        )
        tasks = []
        for row in rows:
            row.broker_token = uuid.uuid4()
            row.broker_lease_until = current + timedelta(
                seconds=settings.notification_publish_lease_seconds
            )
            tasks.append((row.id, row.broker_token, row.priority))
        await db.commit()
    # If Redis fails or a process dies here, the database reservation expires and
    # the next tick republishes. Old messages cannot claim a newer token.
    for identifier, token, priority in tasks:
        from starlette.concurrency import run_in_threadpool

        try:
            await run_in_threadpool(
                celery.send_task,
                "vmis.notifications.deliver_email",
                args=[str(identifier), str(token)],
                queue=f"{settings.notification_namespace}.email_critical"
                if priority >= 2
                else f"{settings.notification_namespace}.email",
                expires=settings.notification_publish_lease_seconds,
            )
        except Exception:
            async with sessions() as db:
                await db.execute(
                    update(EmailJob)
                    .where(
                        EmailJob.id == identifier,
                        EmailJob.broker_token == token,
                        EmailJob.status == "PENDING",
                    )
                    .values(broker_token=None, broker_lease_until=None)
                )
                await db.commit()
            raise
    return len(tasks)


async def publish_signals(sessions, settings: Settings) -> int:
    redis = Redis.from_url(
        settings.redis_url.get_secret_value(),
        socket_connect_timeout=2,
        socket_timeout=2,
    )
    try:
        async with sessions() as db:
            rows = list(
                await db.scalars(
                    select(NotificationReceipt)
                    .where(
                        NotificationReceipt.in_app.is_(True),
                        NotificationReceipt.signaled_at.is_(None),
                    )
                    .order_by(NotificationReceipt.created_at)
                    .limit(settings.notification_batch_size)
                    .with_for_update(skip_locked=True)
                )
            )
            if not rows:
                return 0
            pipe = redis.pipeline(transaction=False)
            for user_id in {row.user_id for row in rows}:
                pipe.publish(
                    f"{settings.notification_namespace}:notifications:{user_id}",
                    "changed",
                )
            await pipe.execute()
            for row in rows:
                row.signaled_at = now()
            await db.commit()
            return len(rows)
    finally:
        await redis.aclose()
