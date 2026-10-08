"""Bounded retention batches; shared content is removed only after all receipts expire."""

from datetime import timedelta

from sqlalchemy import delete, exists, select

from app.modules.emails.models import EmailJob, EmailSendReservation
from app.modules.notifications.models import NotificationMessage, NotificationReceipt
from app.modules.onboarding.models import WorkflowEvent
from app.modules.onboarding.services.common import now


async def cleanup(sessions, settings):
    cutoff = now() - timedelta(days=settings.notification_retention_days)
    async with sessions() as db:
        ids = (
            select(NotificationReceipt.id)
            .where(
                NotificationReceipt.created_at < cutoff,
                ~exists(
                    select(EmailJob.id).where(
                        EmailJob.id == NotificationReceipt.email_job_id,
                        EmailJob.status.in_(["PENDING", "PROCESSING"]),
                    )
                ),
            )
            .order_by(NotificationReceipt.created_at)
            .limit(500)
            .with_for_update(skip_locked=True)
        )
        await db.execute(
            delete(NotificationReceipt).where(NotificationReceipt.id.in_(ids))
        )
        unused = (
            select(NotificationMessage.id)
            .where(
                NotificationMessage.created_at < cutoff,
                ~exists(
                    select(NotificationReceipt.id).where(
                        NotificationReceipt.message_id == NotificationMessage.id
                    )
                ),
            )
            .limit(500)
            .with_for_update(skip_locked=True)
        )
        await db.execute(
            delete(NotificationMessage).where(NotificationMessage.id.in_(unused))
        )
        terminal = (
            select(EmailJob.id)
            .where(
                EmailJob.status.in_(["SENT", "FAILED", "CANCELLED"]),
                EmailJob.created_at < cutoff,
            )
            .limit(500)
            .with_for_update(skip_locked=True)
        )
        await db.execute(delete(EmailJob).where(EmailJob.id.in_(terminal)))
        finished = (
            select(WorkflowEvent.id)
            .where(
                WorkflowEvent.processed_at.is_not(None),
                WorkflowEvent.created_at < cutoff,
                ~exists(
                    select(EmailJob.id).where(
                        EmailJob.workflow_event_id == WorkflowEvent.id
                    )
                ),
            )
            .limit(500)
            .with_for_update(skip_locked=True)
        )
        await db.execute(delete(WorkflowEvent).where(WorkflowEvent.id.in_(finished)))
        quotas = (
            select(EmailSendReservation.id)
            .where(EmailSendReservation.created_at < now() - timedelta(hours=48))
            .limit(500)
            .with_for_update(skip_locked=True)
        )
        await db.execute(
            delete(EmailSendReservation).where(EmailSendReservation.id.in_(quotas))
        )
        await db.commit()
