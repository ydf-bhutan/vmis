import uuid

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.coordinators.services.scope import area_scope, organization_scope
from app.modules.events.models import Event, EventApprovalRequest
from app.modules.service_hours.models import CoordinatorServiceContribution


def co_managed_event(actor_id: uuid.UUID, *, read_only: bool = False):
    return (
        select(CoordinatorServiceContribution.id)
        .where(
            CoordinatorServiceContribution.event_id == Event.id,
            CoordinatorServiceContribution.user_id == actor_id,
            CoordinatorServiceContribution.manages_event.is_(True),
            or_(
                organization_scope(actor_id, read_only=read_only).exists(),
                area_scope(actor_id, read_only=read_only).exists(),
            ),
        )
        .correlate(Event)
        .exists()
    )


def managed_event(actor_id: uuid.UUID, *, read_only: bool = False):
    return or_(
        Event.created_by_user_id == actor_id,
        co_managed_event(actor_id, read_only=read_only),
    )


def draft_visible(actor_id: uuid.UUID):
    """Drafts are private to their creator and co-managers.

    Seeing every event (``events.manage_all``) does not extend to unfinished
    work: an event becomes visible to others once it is submitted or published.
    """
    return or_(Event.status != "DRAFT", managed_event(actor_id, read_only=True))


async def visible_event_ids(
    db: AsyncSession,
    actor_id: uuid.UUID,
    event_ids: set[uuid.UUID],
    *,
    is_admin: bool,
    can_review: bool,
) -> set[uuid.UUID]:
    """The listed events ``require_event_visible(read_only=True)`` would allow."""
    if not event_ids:
        return set()
    conditions = [managed_event(actor_id, read_only=True)]
    if is_admin:
        conditions.append(Event.status != "DRAFT")
    if can_review:
        conditions.append(Event.status == "PENDING_APPROVAL")
        conditions.append(
            select(EventApprovalRequest.id)
            .where(
                EventApprovalRequest.event_id == Event.id,
                EventApprovalRequest.request_type == "CHANGE",
                EventApprovalRequest.status == "PENDING",
            )
            .exists()
        )
    return set(
        await db.scalars(
            select(Event.id).where(Event.id.in_(event_ids), or_(*conditions))
        )
    )


async def on_event_team(db: AsyncSession, event: Event, user_id: uuid.UUID) -> bool:
    """The creator and assigned coordinators run the event; they are not participants.

    Their service is credited through coordinator contributions, and they mark
    the attendance and certificates that participants receive.
    """
    if event.created_by_user_id == user_id:
        return True
    return bool(
        await db.scalar(
            select(
                select(CoordinatorServiceContribution.id)
                .where(
                    CoordinatorServiceContribution.event_id == event.id,
                    CoordinatorServiceContribution.user_id == user_id,
                )
                .exists()
            )
        )
    )


async def co_managed_event_ids(
    db: AsyncSession,
    actor_id: uuid.UUID,
    event_ids: list[uuid.UUID],
    *,
    read_only: bool = False,
) -> set[uuid.UUID]:
    if not event_ids:
        return set()
    return set(
        await db.scalars(
            select(Event.id).where(
                Event.id.in_(event_ids), co_managed_event(actor_id, read_only=read_only)
            )
        )
    )
