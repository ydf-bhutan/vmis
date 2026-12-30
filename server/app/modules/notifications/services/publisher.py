"""Publish recoverable ID/token jobs with bounded in-flight pressure."""

import uuid
from datetime import timedelta

from redis.asyncio import Redis
from sqlalchemy import func, or_, select, update

from app.core.config import Settings
from app.modules.emails.models import EmailJob, EmailSenderPause
from app.modules.emails.services.quota import sender_scope
from app.modules.notifications.models import NotificationMessage, NotificationReceipt
from app.modules.notifications.services.hints import (
    Hint,
    affects_account,
    spread_for,
)
from app.modules.onboarding.services.common import now


async def publish_email_jobs(sessions, settings: Settings, celery) -> int:
    if not settings.email_enabled:
        return 0
    current = now()
    async with sessions() as db:
        pause = await db.get(EmailSenderPause, sender_scope(settings))
        if pause and pause.retry_at > current:
            return 0
        # All publishers share a short reservation lock; no network operation occurs here.
        await db.execute(select(func.pg_advisory_xact_lock(90721021)))
        inflight, normal = (
            await db.execute(
                select(func.count(), func.count().filter(EmailJob.priority < 2))
                .select_from(EmailJob)
                .where(EmailJob.broker_lease_until > current)
            )
        ).one()
        capacity = max(0, settings.notification_max_inflight - inflight)
        normal_cap = settings.notification_max_inflight - min(
            settings.email_critical_inflight_reserve,
            settings.notification_max_inflight - 1,
        )
        statement = select(EmailJob)
        due = (
            statement.where(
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
            .with_for_update(skip_locked=True)
        )
        limit = min(
            capacity, settings.notification_batch_size, 1 if pause else capacity
        )
        rows = list(await db.scalars(due.where(EmailJob.priority >= 2).limit(limit)))
        room_for_normal = min(limit - len(rows), max(0, normal_cap - normal))
        if room_for_normal:
            rows.extend(
                await db.scalars(
                    due.where(EmailJob.priority < 2).limit(room_for_normal)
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
    for index, (identifier, token, priority) in enumerate(tasks):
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
                        EmailJob.id.in_([job_id for job_id, _, _ in tasks[index:]]),
                        EmailJob.broker_token.in_(
                            [task_token for _, task_token, _ in tasks[index:]]
                        ),
                        or_(
                            EmailJob.status == "PENDING",
                            EmailJob.lease_expires_at <= current,
                        ),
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
            rows = (
                await db.execute(
                    select(
                        NotificationReceipt.id,
                        NotificationReceipt.user_id,
                        NotificationMessage.category,
                        NotificationMessage.type,
                    )
                    .join(NotificationReceipt.message)
                    .where(
                        NotificationReceipt.in_app.is_(True),
                        NotificationReceipt.signaled_at.is_(None),
                    )
                    .order_by(NotificationReceipt.created_at)
                    .limit(settings.notification_batch_size)
                )
            ).all()
            if not rows:
                return 0
            hints: dict[uuid.UUID, Hint] = {}
            for _, user_id, category, notification_type in rows:
                hint = Hint(account=affects_account(category, notification_type))
                hints[user_id] = hints.get(user_id, Hint()).merge(hint)
            spread = Hint(spread=spread_for(len(hints)))
            pipe = redis.pipeline(transaction=False)
            for user_id, hint in hints.items():
                pipe.publish(
                    f"{settings.notification_namespace}:notifications:{user_id}",
                    hint.merge(spread).encode(),
                )
            await pipe.execute()
            await db.execute(
                update(NotificationReceipt)
                .where(NotificationReceipt.id.in_([row.id for row in rows]))
                .values(signaled_at=now())
            )
            await db.commit()
            return len(rows)
    finally:
        await redis.aclose()
