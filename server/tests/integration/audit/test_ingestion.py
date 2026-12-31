"""Exercise the durable audit handoff with independent PostgreSQL sessions."""

import asyncio
import uuid

import pytest
from sqlalchemy import delete, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.modules.audit.models import AuditLog, AuditOutbox
from app.modules.audit.services.capture import capture
from app.modules.audit.services.ingestion import drain_batch, status

pytestmark = pytest.mark.asyncio


async def test_ingestion_recovers_from_rollback_and_concurrent_delivery(
    integration_engine,
):
    sessions = async_sessionmaker(integration_engine, expire_on_commit=False)
    target_id = uuid.uuid4()
    event_ids = []
    try:
        async with sessions() as producer:
            await capture(
                producer,
                actor_user_id=None,
                system_name="Synthetic audit worker",
                action="TEST_DISCARDED",
                entity_type="synthetic",
                entity_id=target_id,
            )
            (discarded,) = producer.new
            event_ids.append(discarded.id)
            await producer.flush()
            async with sessions() as reader:
                assert await reader.get(AuditOutbox, discarded.id) is None
            await producer.rollback()

            await capture(
                producer,
                actor_user_id=None,
                system_name="Synthetic audit worker",
                action="TEST_COMMITTED",
                entity_type="synthetic",
                entity_id=target_id,
            )
            (committed,) = producer.new
            invalid_id = uuid.uuid4()
            event_ids.extend((committed.id, invalid_id))
            producer.add(AuditOutbox(id=invalid_id, payload={}))
            await producer.commit()

        async with sessions() as first, sessions() as second:
            await asyncio.gather(drain_batch(first), drain_batch(second))

        async with sessions.begin() as db:
            item = await db.get(AuditLog, committed.id)
            assert item.action == "TEST_COMMITTED"
            assert item.created_at.isoformat() == committed.payload[
                "created_at"
            ].replace("Z", "+00:00")
            assert await db.get(AuditLog, discarded.id) is None
            assert await db.get(AuditOutbox, discarded.id) is None
            assert await db.get(AuditOutbox, committed.id) is None
            assert (
                await db.get(AuditOutbox, invalid_id)
            ).failure_code == "INVALID_EVENT"
            assert (await status(db)).failed_count >= 1
            db.add(AuditOutbox(id=committed.id, payload=committed.payload))

        async with sessions() as db:
            await drain_batch(db)
            assert (
                await db.scalar(
                    select(func.count())
                    .select_from(AuditLog)
                    .where(AuditLog.entity_id == target_id)
                )
                == 1
            )
            assert await db.get(AuditOutbox, committed.id) is None
    finally:
        async with sessions.begin() as db:
            await db.execute(delete(AuditOutbox).where(AuditOutbox.id.in_(event_ids)))
            await db.execute(delete(AuditLog).where(AuditLog.id.in_(event_ids)))


async def test_locks_back_off_without_losing_a_committed_entry(integration_engine):
    sessions = async_sessionmaker(integration_engine, expire_on_commit=False)
    async with sessions.begin() as producer:
        await capture(
            producer,
            actor_user_id=None,
            action="TEST_DATABASE_RETRY",
            entity_type="synthetic",
            entity_id=uuid.uuid4(),
        )
        (staged,) = producer.new
    try:
        async with sessions() as blocker, sessions() as worker:
            # An uncommitted insert blocks the worker's insert for the same event ID.
            await blocker.execute(
                insert(AuditLog).values(
                    id=staged.id,
                    action="UNCOMMITTED",
                    entity_type="synthetic",
                    entity_id=uuid.uuid4(),
                    changes={},
                )
            )
            await drain_batch(worker)
            row = await worker.get(AuditOutbox, staged.id)
            assert row.attempts == 1 and row.failed_at is None
            assert row.available_at > row.enqueued_at
            assert (await status(worker)).retrying_count >= 1
            assert await worker.get(AuditLog, staged.id) is None
            await blocker.rollback()
            await worker.execute(
                update(AuditOutbox)
                .where(AuditOutbox.id == staged.id)
                .values(available_at=func.now())
            )
            await worker.commit()
            await drain_batch(worker)
            assert (
                await worker.get(AuditLog, staged.id)
            ).action == "TEST_DATABASE_RETRY"
            assert await worker.get(AuditOutbox, staged.id) is None
    finally:
        async with sessions.begin() as db:
            await db.execute(delete(AuditOutbox).where(AuditOutbox.id == staged.id))
            await db.execute(delete(AuditLog).where(AuditLog.id == staged.id))
