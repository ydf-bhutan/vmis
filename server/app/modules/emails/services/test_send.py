"""Let an email manager check delivery with one message to their own address."""

import uuid
from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.modules.audit.services.capture import capture
from app.modules.emails.models import EmailJob
from app.modules.emails.schemas.job import EmailEnqueue
from app.modules.emails.services.labels import TEST_KEY
from app.modules.emails.services.queue import EmailService
from app.modules.emails.services.settings import effective_email_settings
from app.modules.onboarding.services.common import WorkflowActor, mutation, now
from app.modules.users.models import User

WAIT_SECONDS = 60


async def send_test_email(
    db: AsyncSession, base: Settings, actor: WorkflowActor
) -> EmailJob:
    async with mutation(db):
        # The lock makes a double click see the first request.
        user = await db.scalar(
            select(User).where(User.id == actor.user_id).with_for_update()
        )
        if user is None:
            raise HTTPException(404, "Account not found")
        if not (await effective_email_settings(db, base)).email_enabled:
            raise HTTPException(
                409, "Outbound email is turned off. Turn it on and save first."
            )
        current = now()
        period = int(current.timestamp()) // WAIT_SECONDS
        keys = [f"{TEST_KEY}{user.id}:{period - back}" for back in range(2)]
        if await db.scalar(
            select(EmailJob.id).where(
                EmailJob.idempotency_key.in_(keys),
                EmailJob.created_at > current - timedelta(seconds=WAIT_SECONDS),
            )
        ):
            raise HTTPException(
                429,
                "You sent a test email less than a minute ago. Wait a minute, then try again.",
                headers={"Retry-After": str(WAIT_SECONDS)},
            )
        job = await EmailService(db).enqueue(
            EmailEnqueue(
                recipient_email=user.email,
                recipient_user_id=user.id,
                template_name="TRANSACTIONAL",
                context={
                    "subject": "VMIS test email",
                    "text": "This is a test from Email Settings.\n\nIf you can read it, VMIS can send email.",
                },
                idempotency_key=keys[0],
                urgent=True,
            )
        )
        await capture(
            db,
            actor_user_id=actor.user_id,
            actor_roles=actor.roles,
            action="TEST_REQUESTED",
            entity_type="email_job",
            entity_id=job.id,
            changes={},
        )
    return job


async def own_test_email(
    db: AsyncSession, actor: WorkflowActor, identifier: uuid.UUID
) -> EmailJob:
    job = await db.scalar(
        select(EmailJob).where(
            EmailJob.id == identifier,
            EmailJob.recipient_user_id == actor.user_id,
            EmailJob.idempotency_key.startswith(TEST_KEY, autoescape=True),
        )
    )
    if job is None:
        raise HTTPException(404, "Test email not found")
    return job
