import uuid
from datetime import timedelta

from sqlalchemy import or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.emails.models import EmailJob
from app.modules.emails.schemas import EmailEnqueue
from app.modules.onboarding.services.common import now


async def enqueue(db: AsyncSession, data: EmailEnqueue) -> EmailJob:
    values = data.model_dump(mode="json")
    values["priority"] = (
        2 if data.template_name in {"ACCOUNT_ACTION", "EMAIL_VERIFICATION"} else 1
    )
    for field in ["recipient_user_id", "workflow_event_id"]:
        values[field] = getattr(data, field)
    result = await db.scalar(
        insert(EmailJob)
        .values(**values)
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
            **item.model_dump(),
            "id": uuid.uuid4(),
            "recipient_email": str(item.recipient_email),
            "priority": 2
            if item.template_name in {"ACCOUNT_ACTION", "EMAIL_VERIFICATION"}
            else 1,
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
    expected = {item.idempotency_key: item.model_dump() for item in items}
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
            .order_by(EmailJob.available_at, EmailJob.id)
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
