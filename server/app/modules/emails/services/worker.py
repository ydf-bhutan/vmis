import asyncio
import logging
import secrets
import uuid
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from datetime import timedelta

from sqlalchemy import delete, exists, select, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.integrations.email.base import EmailDeliveryError, EmailTransport
from app.modules.emails.models import EmailJob, EmailSendReservation
from app.modules.emails.repositories import jobs as repositories
from app.modules.emails.services.dispatch import dispatch_batch
from app.modules.emails.services.quota import (
    EmailLeaseLost,
    record_sender_result,
    reserve,
)
from app.modules.emails.services.template_accounts import SuppressedEmail
from app.modules.emails.services.templates import render
from app.modules.onboarding.models import WorkflowEvent
from app.modules.onboarding.services.common import now

Sessions = Callable[[], AbstractAsyncContextManager[AsyncSession]]
logger = logging.getLogger("vmis.email")


class EmailWorker:
    def __init__(
        self, sessions: Sessions, settings: Settings, transport: EmailTransport
    ):
        self.sessions, self.settings, self.transport = sessions, settings, transport
        self.owner = uuid.uuid4()
        self.next_cleanup = now()

    async def finish(
        self,
        identifier: uuid.UUID,
        status: str,
        error: str | None = None,
        *,
        available_at=None,
        refund_attempt=False,
    ):
        async with self.sessions() as db:
            parent_id = await db.scalar(
                select(EmailJob.workflow_event_id).where(EmailJob.id == identifier)
            )
            if parent_id:
                await db.scalar(
                    select(WorkflowEvent.id)
                    .where(WorkflowEvent.id == parent_id)
                    .with_for_update()
                )
            job = await db.scalar(
                select(EmailJob)
                .where(
                    EmailJob.id == identifier,
                    EmailJob.status == "PROCESSING",
                    EmailJob.lease_owner == self.owner,
                )
                .with_for_update()
            )
            if job is None:
                return
            job.status, job.last_error_code = status, error
            job.lease_owner = job.lease_expires_at = None
            job.broker_token = job.broker_lease_until = None
            job.sent_at = now() if status == "SENT" else None
            if available_at:
                job.available_at = available_at
            if refund_attempt:
                job.attempts = max(0, job.attempts - 1)
            event_id = job.workflow_event_id
            await db.flush()
            if status == "SENT" and event_id:
                unfinished = exists(
                    select(EmailJob.id).where(
                        EmailJob.workflow_event_id == event_id,
                        EmailJob.status != "SENT",
                    )
                )
                await db.execute(
                    update(WorkflowEvent)
                    .where(
                        WorkflowEvent.id == event_id,
                        WorkflowEvent.processed_at.is_not(None),
                        ~unfinished,
                    )
                    .values(delivered_at=now())
                )
            await db.commit()
            logger.info(
                "email_delivery",
                extra={
                    "job_id": str(identifier),
                    "status": status,
                    "error_code": error,
                },
            )

    async def deliver(self, identifier: uuid.UUID):
        reservation_id = uuid.uuid4()
        try:
            async with self.sessions() as db:
                job = await db.scalar(
                    select(EmailJob).where(
                        EmailJob.id == identifier,
                        EmailJob.status == "PROCESSING",
                        EmailJob.lease_owner == self.owner,
                    )
                )
                if not job:
                    return
                attempts, critical = job.attempts, job.priority >= 2
                message = await render(db, job, self.settings)
            async with self.sessions() as db:
                wait_until = await reserve(
                    db,
                    self.settings,
                    critical=critical,
                    job_id=identifier,
                    owner=self.owner,
                    reservation_id=reservation_id,
                )
            if wait_until:
                await self.finish(
                    identifier,
                    "PENDING",
                    "RATE_LIMITED",
                    available_at=wait_until,
                    refund_attempt=True,
                )
                return
            # No long-running database transaction/row lock while awaiting SMTP.
            await self.transport.send(message)
        except SuppressedEmail as error:
            await self.finish(identifier, "CANCELLED", str(error))
            return
        except EmailLeaseLost:
            return
        except EmailDeliveryError as error:
            async with self.sessions() as db:
                retry_at = await record_sender_result(
                    db, self.settings, identifier, error.code, reservation_id
                )
            if retry_at:
                await self.finish(
                    identifier,
                    "PENDING",
                    error.code,
                    available_at=retry_at,
                    refund_attempt=True,
                )
                return
            if error.retryable and attempts < self.settings.email_max_attempts:
                delay = min(
                    self.settings.email_retry_max_seconds,
                    self.settings.email_retry_base_seconds * 2 ** (attempts - 1),
                )
                delay = min(
                    self.settings.email_retry_max_seconds,
                    delay + secrets.randbelow(max(1, delay // 5)),
                )
                await self.finish(
                    identifier,
                    "PENDING",
                    error.code,
                    available_at=now() + timedelta(seconds=delay),
                )
            else:
                await self.finish(identifier, "FAILED", error.code)
            return
        except SQLAlchemyError:
            raise  # Keep the lease recoverable rather than marking a DB outage permanent.
        except Exception:  # noqa: BLE001 - Isolate poison jobs without logging private content.
            # Never stringify provider errors, message payloads or tokens into logs.
            await self.finish(identifier, "FAILED", "INVALID_MESSAGE")
            return
        await self.finish(identifier, "SENT")
        async with self.sessions() as db:
            await record_sender_result(db, self.settings, identifier, None)

    async def tick(self) -> dict[str, int]:
        if not self.settings.email_enabled:
            return {"dispatched": 0, "claimed": 0}
        if self.next_cleanup <= now():
            async with self.sessions() as db:
                await db.execute(
                    delete(EmailSendReservation).where(
                        EmailSendReservation.created_at < now() - timedelta(hours=48)
                    )
                )
                await db.commit()
            self.next_cleanup = now() + timedelta(hours=1)
        async with self.sessions() as db:
            dispatched = await dispatch_batch(db, self.settings)
        async with self.sessions() as db:
            claimed = await repositories.claim(
                db,
                count=self.settings.email_worker_concurrency,
                owner=self.owner,
                lease_seconds=self.settings.email_job_lease_seconds,
                max_attempts=self.settings.email_max_attempts,
            )
        await asyncio.gather(*(self.deliver(identifier) for identifier in claimed))
        return {"dispatched": dispatched, "claimed": len(claimed)}

    async def run(self, stop: asyncio.Event):
        try:
            while not stop.is_set():
                try:
                    result = await self.tick()
                except Exception:  # noqa: BLE001 - Recover from database outages without exposing details.
                    logger.error("email_worker_database_error")
                    result = {"dispatched": 0, "claimed": 0}
                if result["claimed"]:
                    continue
                try:
                    await asyncio.wait_for(
                        stop.wait(), self.settings.email_worker_poll_seconds
                    )
                except TimeoutError:
                    pass
        finally:
            await self.transport.close()
