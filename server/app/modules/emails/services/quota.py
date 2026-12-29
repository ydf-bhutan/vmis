import hashlib
import logging
import uuid
from datetime import datetime, timedelta

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql import ColumnElement

from app.core.config import Settings
from app.modules.emails.models import EmailJob, EmailSenderPause, EmailSendReservation

# These concern the sender or server, not one email. Jobs wait without using attempts.
SENDER_FAILURES = {
    "SMTP_UNREACHABLE": 60,
    "SMTP_SENDER_REJECTED": 300,
    "SMTP_AUTH_ERROR": 300,
    "SMTP_THROTTLED": 900,
    "SMTP_DAILY_LIMIT": 3600,
}
logger = logging.getLogger("vmis.email")


class EmailLeaseLost(Exception):
    pass


def sender_scope(settings: Settings) -> str:
    account = (
        settings.email_smtp_username
        if settings.email_smtp_auth == "PASSWORD"
        else settings.email_from_address
    )
    return hashlib.sha256(
        f"{settings.email_smtp_host.lower()}:{str(account).lower()}".encode()
    ).hexdigest()


def windows(settings: Settings):
    return (
        (
            "minute",
            timedelta(minutes=1),
            settings.email_rate_per_minute,
            settings.email_critical_rate_reserve,
        ),
        (
            "day",
            timedelta(days=1),
            settings.email_daily_limit,
            settings.email_critical_daily_reserve,
        ),
    )


async def oldest_ready_critical(db: AsyncSession, current: datetime) -> datetime | None:
    return await db.scalar(
        select(func.min(EmailJob.created_at)).where(
            EmailJob.priority >= 2,
            EmailJob.status == "PENDING",
            EmailJob.available_at <= current,
        )
    )


async def lock_sender(db: AsyncSession, scope: str) -> datetime:
    await db.execute(
        select(
            func.pg_advisory_xact_lock(
                int.from_bytes(bytes.fromhex(scope)[:8], "big", signed=True)
            )
        )
    )
    current = await db.scalar(select(func.clock_timestamp()))
    assert current is not None
    return current


async def usage(db: AsyncSession, settings: Settings, current: datetime):
    scope = sender_scope(settings)
    result = []
    for name, duration, limit, reserved in windows(settings):
        used, critical = (
            await db.execute(
                select(
                    func.count(),
                    func.count().filter(EmailSendReservation.critical.is_(True)),
                ).where(
                    EmailSendReservation.sender_scope == scope,
                    EmailSendReservation.created_at > current - duration,
                )
            )
        ).one()
        result.append(
            {
                "window": name,
                "limit": limit,
                "reserved": reserved,
                "used": used,
                "critical_used": critical,
            }
        )
    return result


async def reserve(
    db: AsyncSession,
    settings: Settings,
    *,
    critical: bool = False,
    job_id: uuid.UUID | None = None,
    owner: uuid.UUID | None = None,
    reservation_id: uuid.UUID | None = None,
) -> datetime | None:
    """Reserve both windows atomically, with a single recovering sender probe."""
    scope = sender_scope(settings)
    current = await lock_sender(db, scope)
    pause = await db.get(EmailSenderPause, scope)
    waits = [pause.retry_at] if pause and pause.retry_at > current else []
    if waits:
        await db.rollback()
        return max(waits)
    for _, duration, limit, reserved in windows(settings):
        filters = (
            EmailSendReservation.sender_scope == scope,
            EmailSendReservation.created_at > current - duration,
        )
        caps: list[tuple[tuple[ColumnElement[bool], ...], int]] = [(filters, limit)]
        if not critical and reserved:
            caps.append(
                ((*filters, EmailSendReservation.critical.is_(False)), limit - reserved)
            )
        for conditions, cap in caps:
            count = await db.scalar(
                select(func.count())
                .select_from(EmailSendReservation)
                .where(*conditions)
            )
            if count is not None and count >= cap:
                oldest = await db.scalar(
                    select(EmailSendReservation.created_at)
                    .where(*conditions)
                    .order_by(EmailSendReservation.created_at)
                    .offset(count - cap)
                    .limit(1)
                )
                assert oldest is not None
                waits.append(oldest + duration + timedelta(seconds=1))
    if waits:
        await db.rollback()
        return max(waits)
    if job_id is not None and owner is not None:
        renewed = await db.scalar(
            update(EmailJob)
            .where(
                EmailJob.id == job_id,
                EmailJob.status == "PROCESSING",
                EmailJob.lease_owner == owner,
                EmailJob.lease_expires_at > func.clock_timestamp(),
            )
            .values(
                lease_expires_at=func.clock_timestamp()
                + timedelta(seconds=settings.email_job_lease_seconds)
            )
            .returning(EmailJob.id)
        )
        if renewed is None:
            await db.rollback()
            raise EmailLeaseLost
    if pause:
        pause.probe_id = job_id
        pause.retry_at = current + timedelta(seconds=settings.email_job_lease_seconds)
    db.add(
        EmailSendReservation(
            id=reservation_id or uuid.uuid4(),
            sender_scope=scope,
            created_at=current,
            critical=critical,
        )
    )
    await db.commit()
    return None


async def record_sender_result(
    db: AsyncSession,
    settings: Settings,
    job_id: uuid.UUID,
    code: str | None,
    reservation_id: uuid.UUID | None = None,
) -> datetime | None:
    scope = sender_scope(settings)
    cooldown = SENDER_FAILURES.get(code or "")
    if cooldown is None and not await db.scalar(
        select(EmailSenderPause.sender_scope).where(
            EmailSenderPause.sender_scope == scope,
            EmailSenderPause.probe_id == job_id,
        )
    ):
        return None
    current = await lock_sender(db, scope)
    pause = await db.get(EmailSenderPause, scope, populate_existing=True)
    if cooldown and code:
        if code == "SMTP_UNREACHABLE" and reservation_id:
            # The provider never saw this attempt, so an outage must not use up quota.
            await db.execute(
                delete(EmailSendReservation).where(
                    EmailSendReservation.id == reservation_id
                )
            )
        retry_at = current + timedelta(seconds=cooldown)
        if pause is None or pause.reason != code or pause.probe_id:
            logger.warning("email_sender_paused", extra={"error_code": code})
        if pause is None:
            db.add(EmailSenderPause(sender_scope=scope, retry_at=retry_at, reason=code))
        else:
            pause.retry_at = max(retry_at, pause.retry_at)
            pause.reason = code
            pause.probe_id = None
            retry_at = pause.retry_at
        await db.commit()
        return retry_at
    if pause and pause.probe_id == job_id:
        if code is None or code == "SMTP_RECIPIENT_REJECTED":
            await db.delete(pause)
        else:
            pause.probe_id = None
            pause.retry_at = current + timedelta(
                seconds=settings.email_retry_base_seconds
            )
        await db.commit()
    return None
