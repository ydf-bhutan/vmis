"""Tell volunteers when hours they already had are taken away."""

from datetime import timedelta

from sqlalchemy import exists, func, literal, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.modules.events.models import Event
from app.modules.notifications.models import NotificationMessage
from app.modules.notifications.schemas.notification import NotificationSend
from app.modules.notifications.services.notifications import NotificationService
from app.modules.onboarding.services.common import now
from app.modules.service_hours.models import ServiceHourAction, ServiceHourRecord
from app.modules.service_hours.services.admin_credit import counts_toward_hours

KEY = "hours-removed:"
# Attendance is often corrected again within minutes, which gives the hours back.
SETTLE_AFTER = timedelta(hours=1)
# Long enough to survive an outage, without raising old corrections.
TELL_WITHIN = timedelta(days=3)
RECORDS_PER_RUN = 200


async def tell_removed_hours(db: AsyncSession) -> int:
    """One in-app notice per removal that still stands after an hour."""
    current = now()
    removal, other = aliased(ServiceHourAction), aliased(ServiceHourAction)
    same_record = other.service_hour_record_id == removal.service_hour_record_id
    due = (
        select(removal.id, ServiceHourRecord.volunteer_user_id, Event.title)
        .join(ServiceHourRecord, ServiceHourRecord.id == removal.service_hour_record_id)
        .join(Event, Event.id == ServiceHourRecord.event_id)
        .where(
            removal.action == "REJECTED",
            removal.created_at <= current - SETTLE_AFTER,
            removal.created_at > current - TELL_WITHIN,
            ServiceHourRecord.status == "REJECTED",
            counts_toward_hours(ServiceHourRecord.volunteer_user_id, Event.start_at),
            exists().where(
                same_record,
                other.action == "VERIFIED",
                other.created_at < removal.created_at,
            ),
            ~exists().where(same_record, other.created_at > removal.created_at),
            ~exists().where(
                NotificationMessage.idempotency_key
                == func.concat(literal(KEY), removal.id)
            ),
        )
        .order_by(removal.created_at, removal.id)
        .limit(RECORDS_PER_RUN)
    )
    rows = (await db.execute(due)).all()
    for action_id, volunteer_id, title in rows:
        await NotificationService(db).send(
            NotificationSend(
                type="SERVICE_HOURS_REMOVED",
                category="EVENT",
                title="Your service hours changed",
                body=f'Your hours for "{title}" were removed because your attendance was corrected. If you think this is a mistake, contact the event organizer.',
                recipient_ids=[volunteer_id],
                channels=["IN_APP"],
                action_path="/dashboard/volunteer-progress",
                idempotency_key=f"{KEY}{action_id}",
            )
        )
    await db.commit()
    return len(rows)
