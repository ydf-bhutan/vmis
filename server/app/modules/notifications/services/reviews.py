"""Clear review requests from every reviewer's unread list once one is handled."""

import uuid
from datetime import datetime

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.notifications.models import NotificationMessage, NotificationReceipt
from app.modules.onboarding.models import WorkflowEvent
from app.modules.onboarding.services.common import now


async def mark_review_handled(
    db: AsyncSession,
    domain: str,
    entity_id: uuid.UUID | str,
    *,
    before: datetime | None = None,
) -> None:
    """Mark requests to review this item read for everyone; the caller commits.

    `before` protects the request for a later resubmission of the same item.
    """
    requests = select(func.concat("workflow-inbox:", WorkflowEvent.id)).where(
        WorkflowEvent.topic == f"{domain}.REVIEW_REQUIRED",
        WorkflowEvent.payload["entity_id"].astext == str(entity_id),
    )
    if before is not None:
        requests = requests.where(WorkflowEvent.created_at <= before)
    await db.execute(
        update(NotificationReceipt)
        .where(
            NotificationReceipt.message_id.in_(
                select(NotificationMessage.id).where(
                    NotificationMessage.idempotency_key.in_(requests)
                )
            ),
            NotificationReceipt.in_app.is_(True),
            NotificationReceipt.read_at.is_(None),
        )
        # Clearing the signal makes open inboxes refresh their count.
        .values(read_at=now(), signaled_at=None)
        .execution_options(synchronize_session=False)
    )
