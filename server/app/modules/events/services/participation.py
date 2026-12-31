import uuid
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.events.repositories import feedback as feedback_repo
from app.modules.events.repositories import participation as participation_repo
from app.modules.events.repositories.registrations import participant_counts
from app.modules.events.schemas import (
    EventMyParticipationRead,
    EventMyParticipationSummaryRead,
)
from app.modules.events.services.attendance import volunteer_attendance_review_required
from app.modules.events.services.event_feedback import event_feedback_read
from app.modules.events.services.event_views import event_banner_read, rich_text
from app.shared import PaginationParams


async def list_my_participation(
    db: AsyncSession,
    user_id: uuid.UUID,
    pagination: PaginationParams,
    *,
    period: str,
    search: str | None,
):
    registrations, meta = await participation_repo.list_my_participation(
        db, user_id, pagination, period=period, search=search
    )
    event_ids = [registration.event_id for registration in registrations]
    feedback_by_event = await feedback_repo.feedback_for_events(db, event_ids, user_id)
    counts = await participant_counts(db, event_ids)
    now = datetime.now(UTC)
    items = []
    for registration in registrations:
        event = registration.event
        registered_count, _ = counts.get(event.id, (0, 0))
        status = event.status
        if status == "OPEN" and event.end_at and event.end_at <= now:
            status = "COMPLETED"
        elif (
            status == "OPEN"
            and event.capacity is not None
            and registered_count >= event.capacity
        ):
            status = "FULL"
        needs_review = volunteer_attendance_review_required(event, registration, now)
        items.append(
            EventMyParticipationRead(
                event_id=event.id,
                registration_status=registration.status,
                event_title=event.title,
                event_description=rich_text(event.description),
                event_type_name=event.event_type.name,
                event_start_at=event.start_at,
                event_end_at=event.end_at,
                timezone_name=event.timezone_name,
                venue_name=rich_text(event.venue_name or event.address),
                capacity=event.capacity,
                registered_count=registered_count,
                event_status=status,
                banner_image=event_banner_read(event),
                banner_theme=event.banner_theme,
                attendance_status=registration.attendance_status,
                attendance_review_required=needs_review,
                check_in_at=registration.check_in_at,
                check_out_at=registration.check_out_at,
                feedback=(
                    event_feedback_read(feedback_by_event[event.id])
                    if event.id in feedback_by_event
                    else None
                ),
            )
        )
    return items, meta


async def my_participation_summary(
    db: AsyncSession, user_id: uuid.UUID
) -> EventMyParticipationSummaryRead:
    upcoming, awaiting = await participation_repo.my_participation_summary(
        db, user_id, datetime.now(UTC)
    )
    return EventMyParticipationSummaryRead(
        upcoming_events=upcoming,
        attendance_days_awaiting_confirmation=awaiting,
    )
