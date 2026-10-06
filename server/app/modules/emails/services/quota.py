import hashlib
from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.modules.emails.models import EmailSendReservation


def sender_scope(settings: Settings) -> str:
    return hashlib.sha256(
        f"{settings.email_smtp_host.lower()}:{str(settings.email_smtp_username).lower()}".encode()
    ).hexdigest()


async def reserve(db: AsyncSession, settings: Settings) -> datetime | None:
    """Atomic shared rolling limits across processes; denied reservations roll back."""
    scope = sender_scope(settings)
    lock_key = int.from_bytes(bytes.fromhex(scope)[:8], "big", signed=True)
    await db.execute(select(func.pg_advisory_xact_lock(lock_key)))
    current = await db.scalar(select(func.clock_timestamp()))
    assert current is not None
    waits = []
    for duration, limit in [
        (timedelta(seconds=60), settings.email_rate_per_minute),
        (timedelta(hours=24), settings.email_daily_limit),
    ]:
        count = await db.scalar(
            select(func.count())
            .select_from(EmailSendReservation)
            .where(
                EmailSendReservation.sender_scope == scope,
                EmailSendReservation.created_at > current - duration,
            )
        )
        if count and count >= limit:
            oldest = await db.scalar(
                select(EmailSendReservation.created_at)
                .where(
                    EmailSendReservation.sender_scope == scope,
                    EmailSendReservation.created_at > current - duration,
                )
                .order_by(EmailSendReservation.created_at)
                .offset(count - limit)
                .limit(1)
            )
            assert oldest is not None
            waits.append(oldest + duration + timedelta(seconds=1))
    if waits:
        await db.rollback()
        return max(waits)
    db.add(EmailSendReservation(sender_scope=scope, created_at=current))
    await db.commit()
    return None
