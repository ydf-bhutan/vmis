import asyncio
import os
import uuid

import pytest
from sqlalchemy import delete, func, select
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.modules.emails.models import EmailJob, EmailSendReservation
from app.modules.emails.repositories import jobs as repositories
from app.modules.emails.schemas.job import EmailEnqueue
from app.modules.emails.services import EmailService
from app.modules.emails.services.quota import reserve, sender_scope
from app.modules.emails.services.worker import EmailWorker
from app.modules.onboarding.models import WorkflowEvent
from tests.support.email import FakeMail, config

TEST_URL = os.environ.get("TEST_DATABASE_URL")

pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.skipif(not TEST_URL, reason="Requires disposable PostgreSQL"),
]


async def test_independent_workers_claim_once_share_quotas_and_finalize_fanout():
    assert TEST_URL and any(
        word in (make_url(TEST_URL).database or "") for word in ["test", "validation"]
    )
    engine = create_async_engine(TEST_URL)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    prefix = f"concurrency-email:{uuid.uuid4()}"
    event_id = uuid.uuid4()
    settings = config(
        email_enabled=True,
        email_smtp_username=f"qa-{uuid.uuid4().hex}@example.com",
        email_from_address="qa@example.com",
        email_smtp_password="test-password",
        email_worker_concurrency=1,
        email_rate_per_minute=1,
    )
    try:
        async with sessions() as db:
            db.add(
                WorkflowEvent(
                    id=event_id,
                    topic="qa.EMAIL_FANOUT",
                    payload={},
                    processed_at=func.now(),
                    dispatch_status="QUEUED",
                )
            )
            await db.flush()
            identifiers = []
            for index in range(2):
                job = await EmailService(db).enqueue(
                    EmailEnqueue(
                        recipient_email=f"recipient-{index}@example.com",
                        workflow_event_id=event_id,
                        template_name="TRANSACTIONAL",
                        context={
                            "subject": "Concurrent synthetic test",
                            "text": "test",
                        },
                        idempotency_key=f"{prefix}:{index}",
                    )
                )
                identifiers.append(job.id)
            await db.commit()

        async def claim(owner):
            async with sessions() as db:
                return await repositories.claim(
                    db, count=1, owner=owner, lease_seconds=120, max_attempts=5
                )

        first, second = (
            EmailWorker(sessions, settings, FakeMail()),
            EmailWorker(sessions, settings, FakeMail()),
        )
        claimed = await asyncio.gather(claim(first.owner), claim(second.owner))
        assert len(set(claimed[0] + claimed[1])) == 2

        async def quota():
            async with sessions() as db:
                return await reserve(db, settings)

        reservations = await asyncio.gather(quota(), quota())
        assert sum(result is None for result in reservations) == 1
        # Finalization is serialized by parent event so all-SENT is never missed.
        await asyncio.gather(
            first.finish(claimed[0][0], "SENT"), second.finish(claimed[1][0], "SENT")
        )
        async with sessions() as db:
            assert (await db.get(WorkflowEvent, event_id)).delivered_at is not None
            assert (
                await db.scalar(
                    select(func.count())
                    .select_from(EmailJob)
                    .where(EmailJob.id.in_(identifiers), EmailJob.status == "SENT")
                )
                == 2
            )
    finally:
        async with sessions() as db:
            await db.execute(
                delete(EmailJob).where(EmailJob.idempotency_key.startswith(prefix))
            )
            await db.execute(delete(WorkflowEvent).where(WorkflowEvent.id == event_id))
            await db.execute(
                delete(EmailSendReservation).where(
                    EmailSendReservation.sender_scope == sender_scope(settings)
                )
            )
            await db.commit()
        await engine.dispose()
