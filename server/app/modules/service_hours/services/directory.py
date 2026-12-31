"""Verified service-hour totals for already authorized directory entries."""

import uuid
from collections import defaultdict
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.events.models import Event, EventSession
from app.modules.service_hours.models import (
    CoordinatorServiceContribution,
    ServiceHourRecord,
)
from app.modules.service_hours.services.admin_credit import counts_toward_hours
from app.modules.service_hours.services.coordinator_credit import verified_contributions
from app.modules.service_hours.services.creator_credit import (
    creator_credit_requirements,
    creator_credit_window,
)
from app.modules.service_hours.services.credit_windows import (
    contribution_windows,
    duration,
    merge_windows,
)


async def directory_hours(
    db: AsyncSession, user_ids: list[uuid.UUID]
) -> dict[uuid.UUID, tuple[Decimal, Decimal]]:
    if not user_ids:
        return {}
    rows = await db.execute(
        select(ServiceHourRecord.volunteer_user_id, func.sum(ServiceHourRecord.hours))
        .join(Event, Event.id == ServiceHourRecord.event_id)
        .where(
            ServiceHourRecord.volunteer_user_id.in_(user_ids),
            ServiceHourRecord.status == "VERIFIED",
            counts_toward_hours(ServiceHourRecord.volunteer_user_id, Event.start_at),
        )
        .group_by(ServiceHourRecord.volunteer_user_id)
    )
    participation = {user_id: hours for user_id, hours in rows}
    windows = defaultdict(list)
    contributions = await db.scalars(
        verified_contributions().where(
            CoordinatorServiceContribution.user_id.in_(user_ids),
        )
    )
    for contribution in contributions:
        windows[contribution.user_id].extend(contribution_windows(contribution))

    events = await db.execute(
        select(
            Event.created_by_user_id,
            Event.id,
            Event.start_at,
            Event.end_at,
            Event.service_hours,
            EventSession,
        )
        .outerjoin(EventSession, EventSession.event_id == Event.id)
        .where(
            Event.created_by_user_id.in_(user_ids),
            *creator_credit_requirements(),
        )
        .order_by(Event.id, EventSession.start_at)
    )
    remaining: dict[uuid.UUID, Decimal] = {}
    for user_id, event_id, start, end, hours, session in events:
        interval = creator_credit_window(
            event_id, start, end, hours, session, remaining
        )
        if interval is not None:
            windows[user_id].append(interval)
    return {
        user_id: (
            participation.get(user_id, Decimal(0)),
            duration(merge_windows(windows[user_id])).quantize(Decimal("0.01")),
        )
        for user_id in user_ids
    }
