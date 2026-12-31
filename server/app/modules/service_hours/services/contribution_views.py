import uuid
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.events.models import Event
from app.modules.service_hours.models import (
    CoordinatorServiceAction,
    CoordinatorServiceContribution,
)
from app.modules.service_hours.services.admin_credit import counts_toward_hours
from app.modules.service_hours.services.creator_credit import (
    CONTRIBUTION_EVENT_STATUSES,
    completed_creator_events,
    creator_credit_windows,
)
from app.modules.service_hours.services.credit_windows import (
    contribution_windows,
    duration,
    merge_windows,
)
from app.modules.users.models import User, UserProfile
from app.modules.users.repositories.users import display_name

Contribution = CoordinatorServiceContribution


def accepts_contributions(
    status: str, published_at: datetime | None, cancelled_at: datetime | None
) -> bool:
    return (
        status in CONTRIBUTION_EVENT_STATUSES
        and published_at is not None
        and cancelled_at is None
    )


def contribution_window_open(
    status: str,
    published_at: datetime | None,
    cancelled_at: datetime | None,
    end_at: datetime | None,
) -> bool:
    return (
        accepts_contributions(status, published_at, cancelled_at)
        and end_at is not None
        and end_at <= datetime.now(UTC)
    )


async def contribution_view(
    db: AsyncSession, event_id: uuid.UUID | None, user_id: uuid.UUID | None, offset: int
):
    statement = select(
        Contribution,
        Event,
        display_name(),
    ).select_from(Event)
    if user_id is not None:
        statement = (
            statement.outerjoin(
                Contribution,
                and_(
                    Contribution.event_id == Event.id, Contribution.user_id == user_id
                ),
            )
            .join(User, User.id == user_id)
            .outerjoin(UserProfile, UserProfile.user_id == User.id)
            .where(
                or_(
                    Contribution.id.is_not(None),
                    and_(*completed_creator_events(user_id)),
                ),
                counts_toward_hours(user_id, Event.start_at),
            )
        )
    else:
        statement = (
            statement.join(Contribution, Contribution.event_id == Event.id)
            .join(User, User.id == Contribution.user_id)
            .outerjoin(UserProfile, UserProfile.user_id == User.id)
        )
    if event_id is not None:
        statement = statement.where(Event.id == event_id)
    rows = (
        await db.execute(
            statement.order_by(
                func.coalesce(Contribution.created_at, Event.end_at).desc(),
                Event.id,
                Contribution.id,
            )
            .offset(offset)
            .limit(21)
        )
    ).all()
    page = rows[:20]
    versions = {
        record.id: record.version for record, _, _ in page if record is not None
    }
    actions = list(
        await db.scalars(
            select(CoordinatorServiceAction)
            .where(CoordinatorServiceAction.contribution_id.in_(versions))
            .order_by(CoordinatorServiceAction.version)
        )
    )
    grouped: dict[uuid.UUID, list] = {}
    for action in actions:
        if action.version > versions[action.contribution_id]:
            continue
        grouped.setdefault(action.contribution_id, []).append(
            {
                "status": action.status,
                "created_at": action.created_at,
                "actor_user_id": action.actor_user_id,
                "version": action.version,
                **action.snapshot,
            }
        )
    creator_windows = (
        await creator_credit_windows(db, user_id, [event.id for _, event, _ in page])
        if user_id is not None
        else {}
    )
    items = []
    for record, event, name in page:
        contributor_id = record.user_id if record is not None else user_id
        ended = contribution_window_open(
            event.status, event.published_at, event.cancelled_at, event.end_at
        )
        windows = creator_windows.get(event.id)
        automatic_hours = (
            duration(merge_windows(windows)).quantize(Decimal("0.01"))
            if windows
            else None
        )
        items.append(
            {
                "event_id": event.id,
                "user_id": contributor_id,
                "event_title": event.title,
                "name": name,
                "status": record.status if record is not None else "VERIFIED",
                "manages_event": record.manages_event if record is not None else False,
                "automatic_hours": automatic_hours,
                "description": record.description
                if record is not None
                else "Event coordinator credit",
                "event_ended": ended,
                "event_cancelled": event.cancelled_at is not None,
                "feedback": record.feedback if record is not None else None,
                "intervals": record.intervals if record is not None else [],
                "version": record.version if record is not None else 0,
                "hours": duration(contribution_windows(record)).quantize(
                    Decimal("0.01")
                )
                if record is not None
                else (automatic_hours or Decimal(0)),
                "history": grouped.get(record.id, []) if record is not None else [],
            }
        )
    return {"items": items, "has_next": len(rows) > 20}
