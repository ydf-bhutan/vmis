from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.modules.onboarding.models import WorkflowEvent

NOTIFY_ACTIONS = {
    "SUBMITTED",
    "RESUBMITTED",
    "APPROVED",
    "VERIFIED",
    "REVISION_REQUESTED",
    "REJECTED",
    "CANCELLED",
    "PUBLISHED",
    "PSEA_APPROVED",
    "PSEA_REVISION_REQUESTED",
    "PSEA_REJECTED",
}


def review_reference(event: WorkflowEvent) -> str:
    """The record its review page opens, when that is not the reviewed record."""
    return str(event.payload.get("reference") or event.payload["entity_id"])


async def dispatch_event(
    db: AsyncSession, event: WorkflowEvent, settings: Settings
) -> int:
    """Compatibility entry point; Notifications now owns all-channel fanout."""
    from app.modules.notifications.services.dispatch import dispatch_event as dispatch

    count, _ = await dispatch(db, event, settings)
    return count


async def dispatch_batch(db: AsyncSession, settings: Settings) -> int:
    from app.modules.notifications.services.dispatch import dispatch_batch as dispatch

    return await dispatch(db, settings)
