"""Clear review requests from every reviewer's unread list once one is handled."""

import uuid
from datetime import datetime

from sqlalchemy import Select, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.notifications.models import NotificationMessage, NotificationReceipt
from app.modules.onboarding.models import WorkflowEvent
from app.modules.onboarding.services.common import now


async def mark_requests_handled(db: AsyncSession, keys: list[str] | Select) -> None:
    """Mark the notifications with these idempotency keys read; the caller commits."""
    await db.execute(
        update(NotificationReceipt)
        .where(
            NotificationReceipt.message_id.in_(
                select(NotificationMessage.id).where(
                    NotificationMessage.idempotency_key.in_(keys)
                )
            ),
            NotificationReceipt.in_app.is_(True),
            NotificationReceipt.read_at.is_(None),
        )
        # Clearing the signal makes open inboxes refresh their count.
        .values(read_at=now(), signaled_at=None)
        .execution_options(synchronize_session=False)
    )


async def mark_report_handled(
    db: AsyncSession, report_id: uuid.UUID, submitted_at: datetime
) -> None:
    await mark_requests_handled(
        db,
        [
            f"event-report:{report_id}:{action}:{submitted_at.isoformat()}"
            for action in ("submit", "resubmit")
        ],
    )


async def mark_review_handled(
    db: AsyncSession,
    domain: str,
    entity_id: uuid.UUID | str,
    *,
    before: datetime | None = None,
) -> None:
    """`before` protects the request for a later resubmission of the same item."""
    requests = select(func.concat("workflow-inbox:", WorkflowEvent.id)).where(
        WorkflowEvent.topic == f"{domain}.REVIEW_REQUIRED",
        WorkflowEvent.payload["entity_id"].astext == str(entity_id),
    )
    if before is not None:
        requests = requests.where(WorkflowEvent.created_at <= before)
    await mark_requests_handled(db, requests)
