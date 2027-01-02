import uuid
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.emails.models import EmailJob
from app.modules.emails.schemas.job import EmailEnqueue, JobStatus
from app.modules.onboarding.models import WorkflowEvent
from app.modules.onboarding.services.common import now
from app.shared import PaginationParams, paginate_statement
from app.shared.responses import PaginationMeta


async def job_counts(
    db: AsyncSession,
) -> dict[Any, Any]:
    counts = {
        status: count
        for status, count in await db.execute(
            select(EmailJob.status, func.count()).group_by(EmailJob.status)
        )
    }
    return counts


async def last_accepted_at(
    db: AsyncSession,
) -> datetime | None:
    accepted = await db.scalar(
        select(func.max(EmailJob.sent_at)).where(EmailJob.status == "SENT")
    )
    return accepted


async def find_jobs(
    status: JobStatus | None,
    db: AsyncSession,
    pagination: PaginationParams,
) -> tuple[list[EmailJob], PaginationMeta]:
    statement = select(EmailJob)
    if status:
        statement = statement.where(EmailJob.status == status)
    rows, meta = await paginate_statement(
        db, statement.order_by(EmailJob.created_at.desc(), EmailJob.id), pagination
    )
    return rows, meta


async def queue_stats(
    db: AsyncSession,
) -> tuple[dict[Any, Any], datetime | None, dict[Any, Any], datetime | None]:
    counts = {
        status: count
        for status, count in await db.execute(
            select(EmailJob.status, func.count()).group_by(EmailJob.status)
        )
    }
    oldest = await db.scalar(
        select(func.min(EmailJob.created_at)).where(EmailJob.status == "PENDING")
    )
    outbox_counts = {
        status: count
        for status, count in await db.execute(
            select(WorkflowEvent.dispatch_status, func.count()).group_by(
                WorkflowEvent.dispatch_status
            )
        )
    }
    oldest_event = await db.scalar(
        select(func.min(WorkflowEvent.created_at)).where(
            WorkflowEvent.processed_at.is_(None)
        )
    )
    return counts, oldest, outbox_counts, oldest_event


def priority(data: EmailEnqueue) -> int:
    """2 is account email, with its own queue and quota; 1 is urgent; 0 is routine."""
    if data.template_name in {"ACCOUNT_ACTION", "ACCOUNT_NOTICE", "EMAIL_VERIFICATION"}:
        return 2
    return int(data.urgent)


async def enqueue(db: AsyncSession, data: EmailEnqueue) -> EmailJob:
    values = data.model_dump(mode="json", exclude={"urgent"})
    for field in ["recipient_user_id", "workflow_event_id"]:
        values[field] = getattr(data, field)
    result = await db.scalar(
        insert(EmailJob)
        .values(**values, priority=priority(data))
        .on_conflict_do_nothing(index_elements=[EmailJob.idempotency_key])
        .returning(EmailJob.id)
    )
    row = await db.scalar(
        select(EmailJob).where(EmailJob.idempotency_key == data.idempotency_key)
    )
    assert row is not None
    if result is None and any(
        getattr(row, key) != value
        for key, value in values.items()
        if key != "idempotency_key"
    ):
        raise ValueError("Idempotency key already belongs to a different email")
    return row


async def enqueue_many(db: AsyncSession, items: list[EmailEnqueue]) -> list[EmailJob]:
    if not items:
        return []
    values = [
        {
            **item.model_dump(exclude={"urgent"}),
            "id": uuid.uuid4(),
            "recipient_email": str(item.recipient_email),
            "priority": priority(item),
        }
        for item in items
    ]
    await db.execute(
        insert(EmailJob)
        .values(values)
        .on_conflict_do_nothing(index_elements=[EmailJob.idempotency_key])
    )
    rows = list(
        await db.scalars(
            select(EmailJob).where(
                EmailJob.idempotency_key.in_([item.idempotency_key for item in items])
            )
        )
    )
    expected = {
        item.idempotency_key: item.model_dump(exclude={"urgent"}) for item in items
    }
    for row in rows:
        if any(
            getattr(row, key) != value
            for key, value in expected[row.idempotency_key].items()
            if key != "idempotency_key"
        ):
            raise ValueError("Idempotency key already belongs to a different email")
    return rows


async def claim_one(
    db: AsyncSession,
    identifier: uuid.UUID,
    token: uuid.UUID,
    *,
    owner: uuid.UUID,
    lease_seconds: int,
    max_attempts: int,
) -> bool:
    row = await db.scalar(
        select(EmailJob).where(EmailJob.id == identifier).with_for_update()
    )
    current = now()
    if (
        not row
        or row.broker_token != token
        or row.available_at > current
        or (
            row.status != "PENDING"
            and not (
                row.status == "PROCESSING"
                and row.lease_expires_at
                and row.lease_expires_at <= current
            )
        )
    ):
        return False
    if row.attempts >= max_attempts:
        row.status, row.last_error_code = "FAILED", "ATTEMPTS_EXHAUSTED"
        row.lease_owner = row.lease_expires_at = row.broker_token = (
            row.broker_lease_until
        ) = None
        await db.commit()
        return False
    row.status, row.lease_owner = "PROCESSING", owner
    row.lease_expires_at = current + timedelta(seconds=lease_seconds)
    row.attempts += 1
    await db.commit()
    return True


async def claim(
    db: AsyncSession,
    *,
    count: int,
    owner: uuid.UUID,
    lease_seconds: int,
    max_attempts: int,
) -> list[uuid.UUID]:
    current = now()
    rows = list(
        await db.scalars(
            select(EmailJob)
            .where(
                or_(
                    (EmailJob.status == "PENDING") & (EmailJob.available_at <= current),
                    (EmailJob.status == "PROCESSING")
                    & (EmailJob.lease_expires_at <= current),
                )
            )
            .order_by(EmailJob.priority.desc(), EmailJob.available_at, EmailJob.id)
            .limit(count)
            .with_for_update(skip_locked=True)
        )
    )
    claimed = []
    for row in rows:
        if row.attempts >= max_attempts:
            row.status, row.last_error_code = "FAILED", "ATTEMPTS_EXHAUSTED"
            row.lease_owner = row.lease_expires_at = None
            continue
        row.status = "PROCESSING"
        row.lease_owner, row.lease_expires_at = (
            owner,
            current + timedelta(seconds=lease_seconds),
        )
        row.attempts += 1
        claimed.append(row.id)
    await db.commit()
    return claimed
