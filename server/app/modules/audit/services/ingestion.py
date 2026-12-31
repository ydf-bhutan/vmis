"""Promote committed events into the application-visible audit history."""

import logging
from datetime import timedelta

from pydantic import ValidationError
from sqlalchemy import func, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.models import AuditLog, AuditOutbox
from app.modules.audit.schemas.audit_log import AuditEvent, IngestionStatus

BATCH_SIZE = 100
MAX_ATTEMPTS = 8
logger = logging.getLogger(__name__)


async def drain_batch(db: AsyncSession) -> int:
    async with db.begin():
        await db.execute(text("SET LOCAL lock_timeout = '250ms'"))
        current = (await db.execute(select(func.now()))).scalar_one()
        rows = (
            await db.scalars(
                select(AuditOutbox)
                .where(
                    AuditOutbox.failed_at.is_(None), AuditOutbox.available_at <= current
                )
                .order_by(AuditOutbox.available_at, AuditOutbox.id)
                .limit(BATCH_SIZE)
                .with_for_update(skip_locked=True)
            )
        ).all()
        drained = 0
        for row in rows:
            try:
                event = AuditEvent.model_validate(row.payload)
            except ValidationError:
                row.failed_at, row.failure_code = current, "INVALID_EVENT"
                continue
            if event.id != row.id:
                row.failed_at, row.failure_code = current, "EVENT_ID_MISMATCH"
                continue
            try:
                async with db.begin_nested():
                    await db.execute(
                        insert(AuditLog)
                        .values(**event.model_dump())
                        .on_conflict_do_nothing(index_elements=[AuditLog.id])
                    )
            except DBAPIError as exc:
                code = getattr(exc.orig, "sqlstate", None)
                if code in {"55P03", "57014"}:
                    row.attempts += 1
                    if row.attempts >= MAX_ATTEMPTS:
                        row.failed_at, row.failure_code = current, "RETRIES_EXHAUSTED"
                    else:
                        row.available_at = current + timedelta(seconds=2**row.attempts)
                elif code and code.startswith("22"):
                    row.failed_at, row.failure_code = current, "INVALID_EVENT"
                else:
                    # Connection and transaction failures roll back the batch.
                    raise
            else:
                await db.delete(row)
                drained += 1
        for row in rows:
            if row.failed_at is not None:
                logger.warning(
                    "audit_ingestion_quarantined event_id=%s code=%s",
                    row.id,
                    row.failure_code,
                )
        return drained


async def status(db: AsyncSession) -> IngestionStatus:
    pending = AuditOutbox.failed_at.is_(None)
    counts = (
        (
            await db.execute(
                select(
                    func.count().filter(pending).label("pending_count"),
                    func.count()
                    .filter(pending, AuditOutbox.attempts > 0)
                    .label("retrying_count"),
                    func.count().filter(~pending).label("failed_count"),
                    func.min(AuditOutbox.enqueued_at)
                    .filter(pending)
                    .label("oldest_pending_at"),
                )
            )
        )
        .mappings()
        .one()
    )
    return IngestionStatus.model_validate(counts)
