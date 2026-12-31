import uuid
from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy import exists, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.events.models import (
    Event,
    EventCertificate,
    EventRegistration,
    EventSaved,
)
from app.modules.events.repositories import access as access_repo
from app.modules.events.repositories import feedback as feedback_repo
from app.modules.events.repositories import opportunities as opportunities_repo
from app.modules.events.repositories.events import get_event
from app.modules.events.repositories.opportunities import volunteer_opportunities
from app.modules.events.repositories.registrations import (
    participant_counts,
    user_event_registration,
    user_registration_statuses_by_event,
)
from app.modules.events.schemas import EventOpportunityRead, EventVolunteerDetailRead
from app.modules.events.services.attendance import volunteer_attendance_review_required
from app.modules.events.services.event_feedback import event_feedback_read
from app.modules.events.services.event_status import event_status
from app.modules.events.services.event_views import (
    event_banner_read,
    event_read,
    rich_text,
)
from app.modules.events.services.participants import waitlist_position
from app.modules.organizations.models import OrganizationMembership
from app.modules.organizations.models.organization import Organization
from app.modules.users.models import UserProfile
from app.shared import PaginationMeta, PaginationParams


async def _volunteer_audience_context(db: AsyncSession, user_id: uuid.UUID):
    profile = await db.get(UserProfile, user_id)
    memberships = (
        await db.execute(
            select(OrganizationMembership.organization_id, Organization.location_id)
            .join(
                Organization, Organization.id == OrganizationMembership.organization_id
            )
            .where(
                OrganizationMembership.user_id == user_id,
                OrganizationMembership.status == "ACTIVE",
                Organization.status == "ACTIVE",
            )
        )
    ).all()
    from app.modules.locations.repositories.location_repository import hierarchy_cte

    roots = {row.location_id for row in memberships if row.location_id}
    if profile and profile.location_id:
        roots.add(profile.location_id)
    locations = set()
    if roots:
        hierarchy = hierarchy_cte(roots, ancestors=True)
        locations = set(await db.scalars(select(hierarchy.c.id).distinct()))
    return {row.organization_id for row in memberships}, locations


async def volunteer_audience_matches(
    db: AsyncSession, event: Event, user_id: uuid.UUID
) -> bool:
    if event.visibility_scope == "ALL_VOLUNTEERS":
        return True
    if any(link.user_id == user_id for link in event.audience_user_links):
        return True
    organizations, locations = await _volunteer_audience_context(db, user_id)
    return any(
        link.organization_id in organizations for link in event.organization_links
    ) or any(link.dzongkhag_id in locations for link in event.dzongkhag_links)


async def list_volunteer_opportunities(
    db: AsyncSession,
    user_id: uuid.UUID,
    pagination: PaginationParams,
    search: str | None = None,
    *,
    audience: str = "ALL",
    saved_only: bool = False,
    participation_format: str | None = None,
) -> tuple[list[EventOpportunityRead], PaginationMeta]:
    organization_ids, location_ids = await _volunteer_audience_context(db, user_id)
    opportunities, meta = await volunteer_opportunities(
        db,
        pagination,
        user_id=user_id,
        organization_ids=organization_ids,
        location_ids=location_ids,
        search=search,
        audience=audience,
        saved_only=saved_only,
        participation_format=participation_format,
    )
    counts = await participant_counts(db, [event.id for event in opportunities])
    registration_statuses = await user_registration_statuses_by_event(
        db, [event.id for event in opportunities], user_id
    )
    saved_ids = await opportunities_repo.saved_event_ids(
        db, [event.id for event in opportunities], user_id
    )
    result = []
    for event in opportunities:
        registered_count, _ = counts.get(event.id, (0, 0))
        status = event_status(event, registered_count)
        result.append(
            EventOpportunityRead.model_validate(
                {
                    "id": event.id,
                    "title": event.title,
                    "description": rich_text(event.description),
                    "event_type_name": event.event_type.name,
                    "start_at": event.start_at,
                    "end_at": event.end_at,
                    "timezone_name": event.timezone_name,
                    "registration_closes_at": event.registration_closes_at,
                    "participation_format": event.participation_format,
                    "venue_name": rich_text(event.venue_name),
                    "capacity": event.capacity,
                    "registered_count": registered_count,
                    "current_user_registered": registration_statuses.get(event.id)
                    == "REGISTERED",
                    "current_user_waitlisted": registration_statuses.get(event.id)
                    == "WAITLISTED",
                    "is_saved": event.id in saved_ids,
                    "audience_matches": True,
                    "status": status,
                    "audience_scope": event.visibility_scope,
                    "banner_image": event_banner_read(event),
                    "banner_theme": event.banner_theme,
                }
            )
        )
    return result, meta


async def save_volunteer_event(
    db: AsyncSession, event_id: uuid.UUID, user_id: uuid.UUID
) -> None:
    event = await get_event(db, event_id, lock=True)
    if (
        event is None
        or event.published_at is None
        or event.status != "OPEN"
        or event.start_at is None
        or event.end_at is None
        or event.end_at <= datetime.now(UTC)
        or event.cancelled_at is not None
    ):
        raise HTTPException(404, "Event is not available to save")
    if not await volunteer_audience_matches(db, event, user_id):
        raise HTTPException(404, "Event is not available to save")
    registration = await user_event_registration(db, event_id, user_id)
    if (
        event.registration_closes_at is None
        or event.registration_closes_at < datetime.now(UTC)
    ) and not (registration and registration.status == "REGISTERED"):
        raise HTTPException(404, "Event is not available to save")
    if await opportunities_repo.get_saved_event(db, event_id, user_id):
        return
    db.add(EventSaved(event_id=event_id, volunteer_user_id=user_id))
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        if await opportunities_repo.get_saved_event(db, event_id, user_id) is None:
            raise


async def unsave_volunteer_event(
    db: AsyncSession, event_id: uuid.UUID, user_id: uuid.UUID
) -> None:
    saved = await opportunities_repo.get_saved_event(db, event_id, user_id, lock=True)
    if saved is None:
        return
    await db.delete(saved)
    await db.commit()


async def volunteer_event_detail(
    db: AsyncSession, event_id: uuid.UUID, user_id: uuid.UUID
) -> EventVolunteerDetailRead:
    event = await get_event(db, event_id)
    require_volunteer_event_visible(event)
    assert event is not None
    audience_matches = await volunteer_audience_matches(db, event, user_id)
    registration = await user_event_registration(db, event_id, user_id)
    if not audience_matches and registration is None:
        raise HTTPException(404, "Event not found")
    needs_review = bool(
        registration
        and registration.status == "REGISTERED"
        and volunteer_attendance_review_required(event, registration, datetime.now(UTC))
    )
    counts = await participant_counts(db, [event_id])
    registered_count, participated_count = counts.get(event_id, (0, 0))
    event_data = event_read(
        event,
        registered_count=registered_count,
        participated_count=participated_count,
    )
    feedback = None
    if (
        registration
        and registration.status == "REGISTERED"
        and registration.attendance_status == "PRESENT"
        and not needs_review
        and event_data.status in {"COMPLETED", "ARCHIVED"}
    ):
        saved_feedback = await feedback_repo.get_event_feedback(db, event_id, user_id)
        feedback = event_feedback_read(saved_feedback) if saved_feedback else None
    has_certificate = bool(
        registration
        and event_data.status in {"COMPLETED", "ARCHIVED"}
        and await db.scalar(
            select(
                exists().where(
                    EventCertificate.registration_id == registration.id,
                    EventCertificate.status == "ISSUED",
                )
            )
        )
    )
    return EventVolunteerDetailRead(
        **event_data.model_dump(exclude={"meeting_link", "audience_users"}),
        meeting_link=_registered_meeting_link(event, registration),
        current_user_registration_status=registration.status if registration else None,
        current_user_waitlist_position=(
            await waitlist_position(db, event.id, user_id)
            if registration and registration.status == "WAITLISTED"
            else None
        ),
        current_user_audience_matches=audience_matches,
        current_user_on_event_team=await access_repo.on_event_team(db, event, user_id),
        current_user_attendance_status=(
            registration.attendance_status if registration else None
        ),
        current_user_attendance_review_required=needs_review,
        current_user_has_certificate=has_certificate,
        current_user_withdrawn_at=(
            registration.cancelled_at
            if registration and registration.status == "CANCELLED"
            else None
        ),
        current_user_withdrawal_reason=(
            registration.cancellation_reason
            if registration and registration.status == "CANCELLED"
            else None
        ),
        current_user_feedback=feedback,
    )


async def require_volunteer_event_audience(
    db: AsyncSession, event: Event, user_id: uuid.UUID
) -> None:
    require_volunteer_event_visible(event)
    if not await volunteer_audience_matches(db, event, user_id):
        registration = await user_event_registration(db, event.id, user_id)
        if registration is None:
            raise HTTPException(404, "Event not found")


def require_volunteer_event_visible(event: Event | None) -> None:
    if (
        event is None
        or event.published_at is None
        or event.status not in {"OPEN", "COMPLETED", "ARCHIVED"}
        or event.cancelled_at is not None
    ):
        raise HTTPException(404, "Event is not available")


def _registered_meeting_link(
    event: Event, registration: EventRegistration | None
) -> str | None:
    if registration is None or registration.status != "REGISTERED":
        return None
    return event.meeting_link
