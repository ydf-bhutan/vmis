import base64
import json
import uuid
from datetime import UTC, datetime
from io import BytesIO

import qrcode
from fastapi import HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.modules.announcements.services.sanitizer import sanitize_html
from app.modules.coordinators.services.scope import area_scope, organization_scope
from app.modules.event_types.models.event_type import EventType
from app.modules.events import repositories as repo
from app.modules.events.models import (
    Event,
    EventApprovalAction,
    EventApprovalRequest,
    EventDzongkhag,
    EventFeedback,
    EventFile,
    EventFocusArea,
    EventGnhPillar,
    EventOrganization,
    EventRegistration,
    EventReport,
    EventReportFile,
    EventRequiredSkill,
    EventSaved,
    EventSdg,
)
from app.modules.events.repositories import (
    event_participants,
    get_event,
    participant_counts,
    registered_event_ids,
    user_event_registration,
    volunteer_opportunities,
)
from app.modules.events.schemas import (
    EventAttendanceQrCode,
    EventAttendanceQrs,
    EventAttendanceScanInput,
    EventAttendanceScanRead,
    EventAttendanceUpdateInput,
    EventCancelInput,
    EventCertificateRead,
    EventDraftInput,
    EventFeedbackInput,
    EventFeedbackRead,
    EventMyFeedbackRead,
    EventMyParticipationRead,
    EventOpportunityRead,
    EventRead,
    EventRegistrationRead,
    EventRegistrationResult,
    EventReportInput,
    EventReportRead,
    EventReviewInput,
    EventSubmissionPolicy,
    EventVolunteerDetailRead,
)
from app.modules.files.constants import GENERAL_PRIVATE_IMAGE, FileStatus
from app.modules.files.models.file import File
from app.modules.focus_areas.models.focus_area import FocusArea
from app.modules.gnh_pillars.models.gnh_pillar import GnhPillar
from app.modules.locations.models.country import Country
from app.modules.locations.models.location import Location
from app.modules.locations.models.location_type import LocationType
from app.modules.organizations.models import OrganizationMembership
from app.modules.organizations.models.organization import Organization
from app.modules.organizations.models.organization_type import OrganizationType
from app.modules.sdgs.models.sdg import Sdg
from app.modules.skills.models.skill import Skill
from app.modules.users.models import User, UserProfile
from app.modules.volunteers.services import eligibility
from app.shared import PaginationMeta, PaginationParams

MAX_EVENT_FILE_SIZE = 10 * 1024 * 1024
MAX_EVENT_REPORT_IMAGE_SIZE = 5 * 1024 * 1024


def _rich_text(value: str | None) -> str | None:
    return sanitize_html(value) if value else None


def _registration_result(registration: EventRegistration) -> EventRegistrationResult:
    return EventRegistrationResult(
        id=registration.id,
        event_id=registration.event_id,
        status=registration.status,
        registered_at=registration.registered_at,
    )


def _participant_read(registration: EventRegistration) -> EventRegistrationRead:
    volunteer = registration.volunteer
    profile = volunteer.profile
    name = (
        profile.full_name
        if profile and profile.full_name
        else " ".join(
            part
            for part in (
                profile.first_name if profile else None,
                profile.last_name if profile else None,
            )
            if part
        )
        or volunteer.email
    )
    return EventRegistrationRead(
        id=registration.id,
        event_id=registration.event_id,
        volunteer_user_id=volunteer.id,
        volunteer_name=name,
        email=volunteer.email,
        phone=profile.phone if profile else None,
        gender=profile.gender.value if profile and profile.gender else None,
        status=registration.status,
        attendance_status=registration.attendance_status,
        registered_at=registration.registered_at,
        cancelled_at=registration.cancelled_at,
        cancellation_reason=registration.cancellation_reason,
        check_in_at=registration.check_in_at,
        check_out_at=registration.check_out_at,
    )


async def _volunteer_audience_matches(
    db: AsyncSession, event: Event, user_id: uuid.UUID
) -> bool:
    if event.visibility_scope == "ALL_VOLUNTEERS":
        return True
    profile = await db.get(UserProfile, user_id)
    membership = await db.execute(
        select(OrganizationMembership.organization_id, Organization.location_id)
        .join(Organization, Organization.id == OrganizationMembership.organization_id)
        .where(
            OrganizationMembership.user_id == user_id,
            OrganizationMembership.is_primary.is_(True),
            OrganizationMembership.status == "ACTIVE",
            Organization.status == "ACTIVE",
        )
    )
    membership_row = membership.first()
    if membership_row and any(
        link.organization_id == membership_row.organization_id
        for link in event.organization_links
    ):
        return True
    selected_locations = {link.dzongkhag_id for link in event.dzongkhag_links}
    for initial_location_id in (
        profile.location_id if profile else None,
        membership_row.location_id if membership_row else None,
    ):
        location_id = initial_location_id
        ancestors: set[uuid.UUID] = set()
        while location_id and location_id not in ancestors:
            ancestors.add(location_id)
            if location_id in selected_locations:
                return True
            location_id = await db.scalar(
                select(Location.parent_id).where(Location.id == location_id)
            )
    return False


async def list_volunteer_opportunities(
    db: AsyncSession,
    user_id: uuid.UUID,
    pagination: PaginationParams,
    search: str | None = None,
    *,
    audience: str = "ALL",
    saved_only: bool = False,
) -> tuple[list[EventOpportunityRead], PaginationMeta]:
    profile = await db.get(UserProfile, user_id)
    membership = await db.execute(
        select(OrganizationMembership.organization_id, Organization.location_id)
        .join(Organization, Organization.id == OrganizationMembership.organization_id)
        .where(
            OrganizationMembership.user_id == user_id,
            OrganizationMembership.is_primary.is_(True),
            OrganizationMembership.status == "ACTIVE",
            Organization.status == "ACTIVE",
        )
    )
    membership_row = membership.first()
    location_ids: set[uuid.UUID] = set()
    for initial_location_id in (
        profile.location_id if profile else None,
        membership_row.location_id if membership_row else None,
    ):
        location_id = initial_location_id
        while location_id and location_id not in location_ids:
            location_ids.add(location_id)
            location_id = await db.scalar(
                select(Location.parent_id).where(Location.id == location_id)
            )
    opportunities, meta = await volunteer_opportunities(
        db,
        pagination,
        user_id=user_id,
        organization_id=membership_row.organization_id if membership_row else None,
        location_ids=location_ids,
        search=search,
        audience=audience,
        saved_only=saved_only,
    )
    counts = await participant_counts(db, [event.id for event in opportunities])
    registered_ids = await registered_event_ids(
        db, [event.id for event in opportunities], user_id
    )
    saved_ids = await repo.saved_event_ids(
        db, [event.id for event in opportunities], user_id
    )
    result = []
    for event in opportunities:
        registered_count, _ = counts.get(event.id, (0, 0))
        status = event_read(event, registered_count=registered_count).status
        audience_matches = (
            event.visibility_scope == "ALL_VOLUNTEERS"
            or (
                membership_row is not None
                and any(
                    link.organization_id == membership_row.organization_id
                    for link in event.organization_links
                )
            )
            or any(link.dzongkhag_id in location_ids for link in event.dzongkhag_links)
        )
        result.append(
            EventOpportunityRead(
                id=event.id,
                title=event.title,
                description=_rich_text(event.description),
                event_type_name=event.event_type.name,
                start_at=event.start_at,
                end_at=event.end_at,
                registration_closes_at=event.registration_closes_at,
                participation_format=event.participation_format,
                venue_name=_rich_text(event.venue_name),
                capacity=event.capacity,
                registered_count=registered_count,
                current_user_registered=event.id in registered_ids,
                is_saved=event.id in saved_ids,
                audience_matches=audience_matches,
                status=status,
                audience_scope=event.visibility_scope,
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
        or event.start_at <= datetime.now(UTC)
        or event.cancelled_at is not None
    ):
        raise HTTPException(404, "Event is not available to save")
    registration = await user_event_registration(db, event_id, user_id)
    if (
        event.registration_closes_at is None
        or event.registration_closes_at < datetime.now(UTC)
    ) and not (registration and registration.status == "REGISTERED"):
        raise HTTPException(404, "Event is not available to save")
    if await repo.get_saved_event(db, event_id, user_id):
        return
    db.add(EventSaved(event_id=event_id, volunteer_user_id=user_id))
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        if await repo.get_saved_event(db, event_id, user_id) is None:
            raise


async def unsave_volunteer_event(
    db: AsyncSession, event_id: uuid.UUID, user_id: uuid.UUID
) -> None:
    saved = await repo.get_saved_event(db, event_id, user_id, lock=True)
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
    registration = await user_event_registration(db, event_id, user_id)
    audience_matches = await _volunteer_audience_matches(db, event, user_id)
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
        and event_data.status in {"COMPLETED", "ARCHIVED"}
    ):
        saved_feedback = await repo.get_event_feedback(db, event_id, user_id)
        feedback = event_feedback_read(saved_feedback) if saved_feedback else None
    return EventVolunteerDetailRead(
        **event_data.model_dump(),
        current_user_registration_status=registration.status if registration else None,
        current_user_audience_matches=audience_matches,
        current_user_attendance_status=(
            registration.attendance_status if registration else None
        ),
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


def require_volunteer_event_visible(event: Event | None) -> None:
    if (
        event is None
        or event.published_at is None
        or event.status not in {"OPEN", "COMPLETED", "ARCHIVED"}
        or event.cancelled_at is not None
    ):
        raise HTTPException(404, "Event is not available")


async def register_for_event(
    db: AsyncSession, event_id: uuid.UUID, user_id: uuid.UUID
) -> EventRegistrationResult:
    event = await get_event(db, event_id, lock=True)
    if event is None or event.status != "OPEN" or event.published_at is None:
        raise HTTPException(404, "Event is not available for registration")
    now = datetime.now(UTC)
    if not event.start_at or event.start_at <= now:
        raise HTTPException(409, "Registration is closed because the event has started")
    if not event.registration_closes_at or event.registration_closes_at < now:
        raise HTTPException(409, "Registration deadline has passed")
    if not await _volunteer_audience_matches(db, event, user_id):
        raise HTTPException(404, "Event is not available for registration")
    eligibility_result = await eligibility.calculate(db, get_settings(), user_id)
    if not eligibility_result.eligible_for_participation:
        raise HTTPException(
            403,
            {
                "message": "Volunteer is not eligible to register",
                "blocking_reasons": eligibility_result.blocking_reasons,
            },
        )
    profile = await db.get(UserProfile, user_id)
    if eligibility_result.age is not None and (
        (event.min_age is not None and eligibility_result.age < event.min_age)
        or (event.max_age is not None and eligibility_result.age > event.max_age)
    ):
        raise HTTPException(422, "You do not meet this event's age requirements")
    if event.allowed_gender != "ALL" and (
        profile is None
        or profile.gender is None
        or profile.gender.value != event.allowed_gender
    ):
        raise HTTPException(422, "You do not meet this event's gender requirements")
    registration = await user_event_registration(db, event_id, user_id)
    if registration and registration.status == "REGISTERED":
        return _registration_result(registration)
    registered_count = await db.scalar(
        select(func.count(EventRegistration.id)).where(
            EventRegistration.event_id == event_id,
            EventRegistration.status == "REGISTERED",
        )
    )
    if event.capacity is not None and (registered_count or 0) >= event.capacity:
        raise HTTPException(409, "This event is full")
    if registration:
        registration.status = "REGISTERED"
        registration.attendance_status = "NOT_MARKED"
        registration.registered_at = now
        registration.cancelled_at = None
        registration.cancellation_reason = None
        registration.check_in_at = None
        registration.check_out_at = None
    else:
        registration = EventRegistration(
            event_id=event_id,
            volunteer_user_id=user_id,
            registered_at=now,
        )
        db.add(registration)
    await db.commit()
    await db.refresh(registration)
    return _registration_result(registration)


async def cancel_my_registration(
    db: AsyncSession, event_id: uuid.UUID, user_id: uuid.UUID, reason: str
) -> None:
    event = await get_event(db, event_id, lock=True)
    if event is None:
        raise HTTPException(404, "Event not found")
    if event.start_at and event.start_at <= datetime.now(UTC):
        raise HTTPException(
            409, "Registration cannot be cancelled after the event starts"
        )
    registration = await user_event_registration(db, event_id, user_id)
    if registration is None or registration.status != "REGISTERED":
        raise HTTPException(404, "Active registration not found")
    registration.status = "CANCELLED"
    registration.cancelled_at = datetime.now(UTC)
    registration.cancellation_reason = reason
    await db.commit()


async def list_event_participants(
    db: AsyncSession,
    event: Event,
    pagination,
    *,
    search: str | None,
    attendance_status: str | None,
    registration_status: str | None,
):
    registrations, meta = await event_participants(
        db,
        event.id,
        pagination,
        search=search,
        attendance_status=attendance_status,
        registration_status=registration_status,
    )
    return [_participant_read(row) for row in registrations], meta


async def update_participant_attendance(
    db: AsyncSession,
    event: Event,
    registration_id: uuid.UUID,
    data: EventAttendanceUpdateInput,
    actor_id: uuid.UUID,
) -> EventRegistrationRead:
    if event.status != "OPEN" or event.published_at is None:
        raise HTTPException(
            409, "Attendance can only be recorded for a published event"
        )
    registration = await db.scalar(
        select(EventRegistration)
        .where(
            EventRegistration.id == registration_id,
            EventRegistration.event_id == event.id,
            EventRegistration.status == "REGISTERED",
        )
        .with_for_update()
    )
    if registration is None:
        raise HTTPException(404, "Registered participant not found")
    now = datetime.now(UTC)
    if data.action == "CHECK_IN":
        registration.attendance_status = "PRESENT"
        registration.check_in_at = registration.check_in_at or now
    elif data.action == "CHECK_OUT":
        if registration.check_in_at is None:
            raise HTTPException(409, "Check in the participant before check out")
        registration.attendance_status = "PRESENT"
        registration.check_out_at = now
    else:
        registration.attendance_status = data.action
        if data.action != "PRESENT":
            registration.check_in_at = None
            registration.check_out_at = None
    registration.attendance_updated_by_user_id = actor_id
    await db.commit()
    refreshed = await db.scalar(
        select(EventRegistration)
        .where(EventRegistration.id == registration.id)
        .options(selectinload(EventRegistration.volunteer).selectinload(User.profile))
    )
    assert refreshed is not None
    return _participant_read(refreshed)


def _attendance_qr_code(event_id: uuid.UUID, action: str) -> EventAttendanceQrCode:
    payload = json.dumps(
        {
            "type": "VMIS_EVENT_ATTENDANCE",
            "version": 1,
            "event_id": str(event_id),
            "action": action,
        },
        separators=(",", ":"),
    )
    image = qrcode.make(payload)
    image_bytes = BytesIO()
    image.save(image_bytes, format="PNG")
    data_url = "data:image/png;base64," + base64.b64encode(
        image_bytes.getvalue()
    ).decode("ascii")
    return EventAttendanceQrCode(payload=payload, image_data_url=data_url)


async def get_attendance_qrs(
    db: AsyncSession, event_id: uuid.UUID
) -> EventAttendanceQrs:
    event = await get_event(db, event_id)
    if event is None:
        raise HTTPException(404, "Event not found")
    if event.status not in {"OPEN", "FULL", "COMPLETED"} or event.published_at is None:
        raise HTTPException(
            409,
            "Attendance QR codes are available for published events",
        )
    return EventAttendanceQrs(
        event_id=event.id,
        check_in=_attendance_qr_code(event.id, "CHECK_IN"),
        check_out=_attendance_qr_code(event.id, "CHECK_OUT"),
    )


async def scan_event_attendance(
    db: AsyncSession, data: EventAttendanceScanInput, user_id: uuid.UUID
) -> EventAttendanceScanRead:
    try:
        payload = json.loads(data.qr_payload)
        event_id = uuid.UUID(payload["event_id"])
        action = payload["action"]
        if (
            payload.get("type") != "VMIS_EVENT_ATTENDANCE"
            or payload.get("version") != 1
        ):
            raise ValueError
        if action not in {"CHECK_IN", "CHECK_OUT"}:
            raise ValueError
    except (json.JSONDecodeError, KeyError, TypeError, ValueError):
        raise HTTPException(422, "Invalid event attendance QR code") from None

    event = await get_event(db, event_id, lock=True)
    if event is None or event.published_at is None or event.cancelled_at is not None:
        raise HTTPException(404, "Published event not found")
    now = datetime.now(UTC)
    if (
        event.start_at is None
        or event.end_at is None
        or now < event.start_at
        or now > event.end_at
    ):
        raise HTTPException(409, "Attendance scanning is available during event hours")
    registration = await db.scalar(
        select(EventRegistration)
        .where(
            EventRegistration.event_id == event_id,
            EventRegistration.volunteer_user_id == user_id,
            EventRegistration.status == "REGISTERED",
        )
        .with_for_update()
    )
    if registration is None:
        raise HTTPException(403, "Register for this event before scanning attendance")
    if action == "CHECK_IN":
        registration.check_in_at = registration.check_in_at or now
        registration.attendance_status = "PRESENT"
    else:
        if registration.check_in_at is None:
            raise HTTPException(409, "Scan the event check-in QR before check-out")
        registration.check_out_at = registration.check_out_at or now
        registration.attendance_status = "PRESENT"
    registration.attendance_updated_by_user_id = user_id
    await db.commit()
    return EventAttendanceScanRead(
        event_id=event.id,
        event_title=event.title,
        action=action,
        attendance_status="PRESENT",
        check_in_at=registration.check_in_at,
        check_out_at=registration.check_out_at,
    )


async def my_event_certificate(
    db: AsyncSession, event_id: uuid.UUID, user_id: uuid.UUID
) -> EventCertificateRead:
    event = await get_event(db, event_id)
    if event is None or event.published_at is None or event.cancelled_at is not None:
        raise HTTPException(404, "Event certificate not found")
    registration = await db.scalar(
        select(EventRegistration)
        .where(
            EventRegistration.event_id == event_id,
            EventRegistration.volunteer_user_id == user_id,
            EventRegistration.status == "REGISTERED",
            EventRegistration.attendance_status == "PRESENT",
        )
        .options(selectinload(EventRegistration.volunteer).selectinload(User.profile))
    )
    now = datetime.now(UTC)
    completed = event.status in {"COMPLETED", "ARCHIVED"} or (
        event.end_at is not None and event.end_at <= now
    )
    if registration is None or not completed:
        raise HTTPException(404, "Certificate is available after verified attendance")
    profile = registration.volunteer.profile
    volunteer_name = (
        profile.full_name
        if profile and profile.full_name
        else " ".join(
            part
            for part in (
                profile.first_name if profile else None,
                profile.last_name if profile else None,
            )
            if part
        )
        or registration.volunteer.email
    )
    issued_at = event.completed_at or event.end_at or now
    return EventCertificateRead(
        certificate_number=f"VMIS-{issued_at.year}-{registration.id.hex[:10].upper()}",
        volunteer_name=volunteer_name,
        event_id=event.id,
        event_title=event.title,
        event_type_name=event.event_type.name,
        event_start_at=event.start_at,
        event_end_at=event.end_at,
        issued_at=issued_at,
    )


def event_report_read(report: EventReport) -> EventReportRead:
    return EventReportRead(
        id=report.id,
        event_id=report.event_id,
        submitted_by_user_id=report.submitted_by_user_id,
        event_summary=sanitize_html(report.event_summary),
        results_challenges=sanitize_html(report.results_challenges),
        submitted_at=report.submitted_at,
        attachments=[
            {
                "id": link.file.id,
                "original_filename": link.file.original_filename,
                "mime_type": link.file.detected_mime_type or link.file.mime_type,
                "size_bytes": link.file.size_bytes,
            }
            for link in report.attachments
            if link.file.deleted_at is None
        ],
    )


def event_feedback_read(feedback: EventFeedback) -> EventFeedbackRead:
    profile = feedback.volunteer.profile
    volunteer_name = (
        profile.full_name
        if profile and profile.full_name
        else " ".join(
            part
            for part in (
                profile.first_name if profile else None,
                profile.last_name if profile else None,
            )
            if part
        )
        or feedback.volunteer.email
    )
    return EventFeedbackRead(
        id=feedback.id,
        event_id=feedback.event_id,
        volunteer_user_id=feedback.volunteer_user_id,
        volunteer_name=volunteer_name,
        content=feedback.content,
        submitted_at=feedback.submitted_at,
    )


async def list_my_event_feedback(
    db: AsyncSession, user_id: uuid.UUID, pagination: PaginationParams
):
    registrations, meta = await repo.list_my_feedback_events(db, user_id, pagination)
    feedback_by_event = await repo.feedback_for_events(
        db, [registration.event_id for registration in registrations], user_id
    )
    items = []
    for registration in registrations:
        feedback = feedback_by_event.get(registration.event_id)
        items.append(
            EventMyFeedbackRead(
                event_id=registration.event.id,
                event_title=registration.event.title,
                event_start_at=registration.event.start_at,
                event_end_at=registration.event.end_at,
                feedback=event_feedback_read(feedback) if feedback else None,
            )
        )
    return items, meta


async def list_my_participation(
    db: AsyncSession,
    user_id: uuid.UUID,
    pagination: PaginationParams,
    *,
    period: str,
    search: str | None,
):
    registrations, meta = await repo.list_my_participation(
        db, user_id, pagination, period=period, search=search
    )
    event_ids = [registration.event_id for registration in registrations]
    feedback_by_event = await repo.feedback_for_events(db, event_ids, user_id)
    counts = await participant_counts(db, event_ids)
    items = []
    for registration in registrations:
        event = registration.event
        registered_count, _ = counts.get(event.id, (0, 0))
        status = event.status
        if status == "OPEN" and event.end_at and event.end_at <= datetime.now(UTC):
            status = "COMPLETED"
        elif (
            status == "OPEN"
            and event.capacity is not None
            and registered_count >= event.capacity
        ):
            status = "FULL"
        items.append(
            EventMyParticipationRead(
                event_id=event.id,
                event_title=event.title,
                event_description=_rich_text(event.description),
                event_type_name=event.event_type.name,
                event_start_at=event.start_at,
                event_end_at=event.end_at,
                venue_name=_rich_text(event.venue_name or event.address),
                capacity=event.capacity,
                registered_count=registered_count,
                event_status=status,
                attendance_status=registration.attendance_status,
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


async def list_event_feedback(
    db: AsyncSession,
    event_id: uuid.UUID,
    actor_id: uuid.UUID,
    pagination: PaginationParams,
):
    event = await get_event(db, event_id)
    if event is None:
        raise HTTPException(404, "Event not found")
    is_admin, can_review = await event_visibility_context(db, actor_id)
    require_event_visible(event, actor_id, is_admin=is_admin, can_review=can_review)
    feedback_rows, meta = await repo.list_event_feedback(db, event_id, pagination)
    return [event_feedback_read(row) for row in feedback_rows], meta


async def submit_event_feedback(
    db: AsyncSession,
    event_id: uuid.UUID,
    data: EventFeedbackInput,
    user_id: uuid.UUID,
) -> EventFeedbackRead:
    event = await get_event(db, event_id, lock=True)
    if event is None:
        raise HTTPException(404, "Event not found")
    completed = event.status in {"COMPLETED", "ARCHIVED"} or (
        event.status == "OPEN"
        and event.end_at is not None
        and event.end_at <= datetime.now(UTC)
    )
    if not completed or event.cancelled_at is not None:
        raise HTTPException(409, "Feedback is available after the event is completed")
    registration = await db.scalar(
        select(EventRegistration)
        .where(
            EventRegistration.event_id == event_id,
            EventRegistration.volunteer_user_id == user_id,
            EventRegistration.status == "REGISTERED",
            EventRegistration.attendance_status == "PRESENT",
        )
        .with_for_update()
    )
    if registration is None:
        raise HTTPException(403, "Only volunteers marked present can submit feedback")
    feedback = await repo.get_event_feedback(db, event_id, user_id, lock=True)
    if feedback is not None:
        raise HTTPException(409, "Feedback has already been submitted and is read-only")
    feedback = EventFeedback(
        event_id=event_id,
        volunteer_user_id=user_id,
        content=data.content,
        submitted_at=datetime.now(UTC),
    )
    db.add(feedback)
    await db.commit()
    saved = await repo.get_event_feedback(db, event_id, user_id)
    assert saved is not None
    return event_feedback_read(saved)


async def read_event_report(
    db: AsyncSession, event_id: uuid.UUID, actor_id: uuid.UUID
) -> EventReportRead | None:
    event = await get_event(db, event_id)
    if event is None:
        raise HTTPException(404, "Event not found")
    is_admin, can_review = await event_visibility_context(db, actor_id)
    require_event_visible(event, actor_id, is_admin=is_admin, can_review=can_review)
    report = await repo.get_event_report(db, event_id)
    return event_report_read(report) if report else None


async def save_event_report(
    db: AsyncSession,
    event_id: uuid.UUID,
    data: EventReportInput,
    actor_id: uuid.UUID,
) -> EventReportRead:
    event = await get_event(db, event_id, lock=True)
    if event is None:
        raise HTTPException(404, "Event not found")
    await _require_owner_or_admin(db, event, actor_id)
    now = datetime.now(UTC)
    completed = (
        event.published_at is not None
        and event.cancelled_at is None
        and (
            event.completed_at is not None
            or (
                event.end_at is not None
                and event.end_at <= now
                and event.status in {"OPEN", "ARCHIVED"}
            )
        )
    )
    if not completed:
        raise HTTPException(409, "The event report is available after completion")

    report = await repo.get_event_report(db, event_id)
    current_file_ids = (
        {link.file_id for link in report.attachments} if report else set()
    )
    files = []
    if data.attachment_file_ids:
        files = list(
            (
                await db.scalars(
                    select(File)
                    .where(
                        File.id.in_(data.attachment_file_ids),
                        or_(
                            File.uploaded_by_user_id == actor_id,
                            File.id.in_(current_file_ids),
                        ),
                        File.status == FileStatus.READY,
                        File.deleted_at.is_(None),
                        File.purpose == GENERAL_PRIVATE_IMAGE,
                    )
                    .with_for_update()
                )
            ).all()
        )
        if len(files) != len(data.attachment_file_ids):
            raise HTTPException(422, "One or more report images are unavailable")
        for file in files:
            mime_type = file.detected_mime_type or file.mime_type
            if (
                mime_type not in {"image/png", "image/jpeg"}
                or file.size_bytes is None
                or file.size_bytes <= 0
                or file.size_bytes > MAX_EVENT_REPORT_IMAGE_SIZE
                or (not file.is_temporary and file.id not in current_file_ids)
            ):
                raise HTTPException(
                    422,
                    "Report evidence must be your verified PNG or JPEG uploads of 5 MB or less",
                )

    if report is None:
        report = EventReport(
            event_id=event.id,
            submitted_by_user_id=actor_id,
            event_summary=data.event_summary,
            results_challenges=data.results_challenges,
            submitted_at=now,
            attachments=[],
        )
        db.add(report)
        await db.flush()
    else:
        report.submitted_by_user_id = actor_id
        report.event_summary = data.event_summary
        report.results_challenges = data.results_challenges
        report.submitted_at = now
        requested_file_ids = set(data.attachment_file_ids)
        report.attachments[:] = [
            link for link in report.attachments if link.file_id in requested_file_ids
        ]

    for file in files:
        file.is_temporary = False
        file.expires_at = None
        if file.id not in current_file_ids:
            report.attachments.append(
                EventReportFile(file_id=file.id, uploaded_by_user_id=actor_id)
            )

    await db.commit()
    saved = await repo.get_event_report(db, event_id)
    assert saved is not None
    return event_report_read(saved)


async def get_submission_policy(
    db: AsyncSession, actor_id: uuid.UUID
) -> EventSubmissionPolicy:
    area_id = await db.scalar(
        select(Location.id).where(Location.id.in_(area_scope(actor_id))).limit(1)
    )
    if area_id is not None:
        return EventSubmissionPolicy(submission_mode="APPROVAL_REQUIRED")

    school_id = await db.scalar(
        select(Organization.id)
        .join(
            OrganizationType, OrganizationType.id == Organization.organization_type_id
        )
        .where(
            Organization.id.in_(organization_scope(actor_id)),
            OrganizationType.code == "SCHOOL",
        )
        .limit(1)
    )
    if school_id is not None:
        return EventSubmissionPolicy(submission_mode="DIRECT_PUBLISH")

    from app.modules.permissions.repositories import get_user_permission_codes

    permissions = await get_user_permission_codes(db, actor_id)
    if "events.approve" in permissions:
        return EventSubmissionPolicy(submission_mode="DIRECT_PUBLISH")
    raise HTTPException(
        403, "Only an assigned school or Dzongkhag coordinator can publish events"
    )


def event_read(
    event: Event, *, registered_count: int = 0, participated_count: int = 0
) -> EventRead:
    status = event.status
    now = datetime.now(UTC)
    if status == "OPEN" and event.end_at and event.end_at <= now:
        status = "COMPLETED"
    elif (
        status == "OPEN"
        and event.capacity is not None
        and registered_count >= event.capacity
    ):
        status = "FULL"
    approval = (
        sorted(event.approval_requests, key=lambda row: row.submitted_at)[-1:]
        if event.approval_requests
        else []
    )

    return EventRead(
        id=event.id,
        title=event.title,
        description=_rich_text(event.description),
        event_type_id=event.event_type_id,
        event_type_name=event.event_type.name,
        created_by_user_id=event.created_by_user_id,
        start_at=event.start_at,
        end_at=event.end_at,
        registration_closes_at=event.registration_closes_at,
        participation_format=event.participation_format,
        venue_name=_rich_text(event.venue_name or event.address),
        capacity=event.capacity,
        registered_count=registered_count,
        participated_count=participated_count,
        min_age=event.min_age,
        max_age=event.max_age,
        allowed_gender=event.allowed_gender,
        allowance_provided=event.allowance_provided,
        allowance_amount=event.allowance_amount,
        allowance_payment_basis=event.allowance_payment_basis,
        visibility_scope=event.visibility_scope,
        audience_organizations=[
            {"id": link.organization.id, "name": link.organization.name}
            for link in event.organization_links
        ],
        audience_dzongkhags=[
            {"id": link.dzongkhag.id, "name": link.dzongkhag.name}
            for link in event.dzongkhag_links
        ],
        status=status,
        approval_status=event.approval_status,
        approval_comment=approval[0].comment if approval else None,
        published_at=event.published_at,
        completed_at=event.completed_at,
        cancelled_at=event.cancelled_at,
        cancellation_reason=event.cancellation_reason,
        archived_at=event.archived_at,
        created_at=event.created_at,
        updated_at=event.updated_at,
        required_skills=[
            {"id": link.skill.id, "name": link.skill.name} for link in event.skill_links
        ],
        focus_areas=[
            {"id": link.focus_area.id, "name": link.focus_area.name}
            for link in event.focus_area_links
        ],
        sdgs=[{"id": link.sdg.id, "name": link.sdg.name} for link in event.sdg_links],
        gnh_pillars=[
            {"id": link.gnh_pillar.id, "name": link.gnh_pillar.name}
            for link in event.gnh_pillar_links
        ],
        attachments=[
            {
                "id": link.file.id,
                "original_filename": link.file.original_filename,
                "mime_type": link.file.detected_mime_type or link.file.mime_type,
                "size_bytes": link.file.size_bytes,
            }
            for link in event.file_links
            if link.file.deleted_at is None
        ],
    )


async def event_visibility_context(
    db: AsyncSession, actor_id: uuid.UUID
) -> tuple[bool, bool]:
    from app.modules.permissions.repositories import get_user_permission_codes
    from app.modules.permissions.repositories.permissions import user_has_active_role

    permissions = await get_user_permission_codes(db, actor_id)
    is_admin = await user_has_active_role(db, actor_id, "ADMIN")
    return is_admin, "events.approve" in permissions


def require_event_visible(
    event: Event,
    actor_id: uuid.UUID,
    *,
    is_admin: bool,
    can_review: bool,
) -> None:
    if (
        not is_admin
        and event.created_by_user_id != actor_id
        and not (can_review and event.status == "PENDING_APPROVAL")
    ):
        raise HTTPException(404, "Event not found")


async def _require_owner_or_admin(
    db: AsyncSession, event: Event, actor_id: uuid.UUID
) -> None:
    if event.created_by_user_id == actor_id:
        return
    from app.modules.permissions.repositories.permissions import user_has_active_role

    if not await user_has_active_role(db, actor_id, "ADMIN"):
        raise HTTPException(404, "Event not found")


async def require_event_management_access(
    db: AsyncSession, event: Event, actor_id: uuid.UUID
) -> None:
    await _require_owner_or_admin(db, event, actor_id)


async def _check_active_ids(
    db: AsyncSession, model, ids: list[uuid.UUID], label: str
) -> None:
    if not ids:
        return
    found = set(
        (
            await db.scalars(
                select(model.id).where(model.id.in_(ids), model.is_active.is_(True))
            )
        ).all()
    )
    if found != set(ids):
        raise HTTPException(422, f"One or more selected {label} are unavailable")


async def _apply_input(
    db: AsyncSession, event: Event, data: EventDraftInput, actor_id: uuid.UUID
) -> None:
    event_type = await db.scalar(
        select(EventType).where(
            EventType.id == data.event_type_id, EventType.is_active.is_(True)
        )
    )
    if event_type is None:
        raise HTTPException(422, "Selected event type is unavailable")
    await _check_active_ids(db, Skill, data.skill_ids, "skills")
    await _check_active_ids(db, FocusArea, data.focus_area_ids, "focus areas")
    await _check_active_ids(db, Sdg, data.sdg_ids, "SDGs")
    await _check_active_ids(db, GnhPillar, data.gnh_pillar_ids, "GNH pillars")
    if data.organization_ids:
        valid_organizations = set(
            (
                await db.scalars(
                    select(Organization.id)
                    .join(
                        OrganizationType,
                        OrganizationType.id == Organization.organization_type_id,
                    )
                    .where(
                        Organization.id.in_(data.organization_ids),
                        Organization.status == "ACTIVE",
                        OrganizationType.is_active.is_(True),
                    )
                )
            ).all()
        )
        if valid_organizations != set(data.organization_ids):
            raise HTTPException(
                422, "One or more selected organizations are unavailable"
            )
    if data.dzongkhag_ids:
        valid_dzongkhags = set(
            (
                await db.scalars(
                    select(Location.id)
                    .join(LocationType, LocationType.id == Location.location_type_id)
                    .join(Country, Country.id == Location.country_id)
                    .where(
                        Location.id.in_(data.dzongkhag_ids),
                        Location.is_active.is_(True),
                        LocationType.is_active.is_(True),
                        LocationType.code == "DZONGKHAG",
                        Country.iso2 == "BT",
                    )
                )
            ).all()
        )
        if valid_dzongkhags != set(data.dzongkhag_ids):
            raise HTTPException(422, "One or more selected Dzongkhags are unavailable")

    values = data.model_dump(
        exclude={
            "skill_ids",
            "focus_area_ids",
            "sdg_ids",
            "gnh_pillar_ids",
            "attachment_file_ids",
            "organization_ids",
            "dzongkhag_ids",
        }
    )
    for name, value in values.items():
        setattr(event, name, value)

    event.skill_links = [EventRequiredSkill(skill_id=item) for item in data.skill_ids]
    event.focus_area_links = [
        EventFocusArea(focus_area_id=item) for item in data.focus_area_ids
    ]
    event.sdg_links = [EventSdg(sdg_id=item) for item in data.sdg_ids]
    event.gnh_pillar_links = [
        EventGnhPillar(gnh_pillar_id=item) for item in data.gnh_pillar_ids
    ]
    event.organization_links = (
        [EventOrganization(organization_id=item) for item in data.organization_ids]
        if data.visibility_scope == "RESTRICTED"
        else []
    )
    event.dzongkhag_links = (
        [EventDzongkhag(dzongkhag_id=item) for item in data.dzongkhag_ids]
        if data.visibility_scope == "RESTRICTED"
        else []
    )

    current_links = {link.file_id: link for link in event.file_links}
    requested = set(data.attachment_file_ids)
    new_ids = requested - current_links.keys()
    if new_ids:
        files = list(
            (
                await db.scalars(
                    select(File).where(File.id.in_(new_ids)).with_for_update()
                )
            ).all()
        )
        if len(files) != len(new_ids):
            raise HTTPException(422, "One or more uploaded event files are unavailable")
        for file in files:
            if (
                file.uploaded_by_user_id != actor_id
                or file.purpose != "GENERAL_PRIVATE_DOCUMENT"
                or file.status != FileStatus.READY
                or file.deleted_at is not None
                or file.detected_mime_type != "application/pdf"
                or not file.size_bytes
                or file.size_bytes > MAX_EVENT_FILE_SIZE
            ):
                raise HTTPException(
                    422,
                    "Event attachments must be your verified PDF uploads of 10 MB or less",
                )
            file.is_temporary = False
            file.expires_at = None
            event.file_links.append(
                EventFile(file_id=file.id, uploaded_by_user_id=actor_id)
            )
    removed = set(current_links) - requested
    if removed:
        for file_id in removed:
            file = current_links[file_id].file
            file.status = FileStatus.DELETED
            file.deleted_at = datetime.now(UTC)
        event.file_links = [
            link for link in event.file_links if link.file_id not in removed
        ]


async def create_draft(
    db: AsyncSession, data: EventDraftInput, actor_id: uuid.UUID
) -> EventRead:
    event = Event(
        title=data.title,
        event_type_id=data.event_type_id,
        created_by_user_id=actor_id,
        skill_links=[],
        focus_area_links=[],
        sdg_links=[],
        gnh_pillar_links=[],
        organization_links=[],
        dzongkhag_links=[],
        file_links=[],
    )
    db.add(event)
    try:
        await db.flush()
        await _apply_input(db, event, data, actor_id)
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            409, "The event could not be saved because a related record changed"
        ) from None
    except BaseException:
        await db.rollback()
        raise
    saved = await get_event(db, event.id)
    assert saved is not None
    return event_read(saved)


async def update_draft(
    db: AsyncSession, event_id: uuid.UUID, data: EventDraftInput, actor_id: uuid.UUID
) -> EventRead:
    event = await get_event(db, event_id, lock=True)
    if event is None:
        raise HTTPException(404, "Event not found")
    if event.status == "REJECTED" and event.created_by_user_id != actor_id:
        raise HTTPException(404, "Event not found")
    await _require_owner_or_admin(db, event, actor_id)
    if event.status not in {"DRAFT", "REJECTED"}:
        raise HTTPException(409, "Only draft or rejected events can be edited")
    try:
        await _apply_input(db, event, data, actor_id)
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            409, "The event could not be updated because a related record changed"
        ) from None
    except BaseException:
        await db.rollback()
        raise
    saved = await get_event(db, event_id)
    assert saved is not None
    return event_read(saved)


def _validate_publish_ready(event: Event) -> None:
    if not event.start_at or not event.end_at or not event.capacity:
        raise HTTPException(
            422, "Add the event schedule and volunteer capacity before submitting"
        )
    if not event.registration_closes_at:
        raise HTTPException(422, "Set a registration deadline before submitting")
    if event.allowance_provided and (
        event.allowance_amount is None or event.allowance_payment_basis is None
    ):
        raise HTTPException(
            422, "Set the allowance amount and payment basis before submitting"
        )
    if event.visibility_scope == "RESTRICTED" and not (
        event.organization_links or event.dzongkhag_links
    ):
        raise HTTPException(
            422, "Select at least one organization or Dzongkhag before submitting"
        )
    if event.participation_format in {"IN_PERSON", "HYBRID"} and not (
        event.venue_name or event.address
    ):
        raise HTTPException(422, "Add a venue or meeting point before submitting")


async def publish_event(
    db: AsyncSession, event_id: uuid.UUID, actor_id: uuid.UUID
) -> EventRead:
    event = await get_event(db, event_id, lock=True)
    if event is None:
        raise HTTPException(404, "Event not found")
    if event.status not in {"DRAFT", "REJECTED"}:
        raise HTTPException(409, "Only a draft or rejected event can be submitted")
    if event.status == "REJECTED" and event.created_by_user_id != actor_id:
        raise HTTPException(404, "Event not found")
    await _require_owner_or_admin(db, event, actor_id)
    _validate_publish_ready(event)
    now = datetime.now(UTC)
    policy = await get_submission_policy(db, actor_id)
    if policy.submission_mode == "APPROVAL_REQUIRED":
        request = EventApprovalRequest(
            event_id=event.id,
            submitted_by_user_id=actor_id,
            status="PENDING",
            submitted_at=now,
        )
        event.status = "PENDING_APPROVAL"
        event.approval_status = "PENDING"
        event.approval_requests.append(request)
    else:
        event.status = "OPEN"
        event.approval_status = "NOT_SUBMITTED"
        event.published_at = now
    await db.commit()
    saved = await get_event(db, event_id)
    assert saved is not None
    return event_read(saved)


async def review_event(
    db: AsyncSession, event_id: uuid.UUID, data: EventReviewInput, actor_id: uuid.UUID
) -> EventRead:
    event = await get_event(db, event_id, lock=True)
    if event is None:
        raise HTTPException(404, "Event not found")
    if event.status != "PENDING_APPROVAL":
        raise HTTPException(409, "Event is not awaiting approval")
    request = max(event.approval_requests, key=lambda row: row.submitted_at)
    action = "APPROVED" if data.decision == "APPROVE" else "REJECTED"
    now = datetime.now(UTC)
    request.status = action
    request.reviewed_by_user_id = actor_id
    request.comment = data.comment
    request.resolved_at = now
    db.add(
        EventApprovalAction(
            approval_request_id=request.id,
            actor_user_id=actor_id,
            action=action,
            comment=data.comment,
        )
    )
    event.approval_status = action
    event.status = "OPEN" if action == "APPROVED" else "REJECTED"
    if action == "APPROVED":
        event.published_at = now
    await db.commit()
    saved = await get_event(db, event_id)
    assert saved is not None
    return event_read(saved)


async def cancel_event(
    db: AsyncSession,
    event_id: uuid.UUID,
    data: EventCancelInput,
    actor_id: uuid.UUID,
) -> EventRead:
    event = await get_event(db, event_id, lock=True)
    if event is None:
        raise HTTPException(404, "Event not found")
    await _require_owner_or_admin(db, event, actor_id)
    if event.status not in {"OPEN", "PENDING_APPROVAL"}:
        raise HTTPException(409, "Only a published or pending event can be cancelled")
    event.status = "CANCELLED"
    event.cancelled_at = datetime.now(UTC)
    event.cancellation_reason = data.reason
    await db.commit()
    saved = await get_event(db, event_id)
    assert saved is not None
    return event_read(saved)


async def complete_event(
    db: AsyncSession, event_id: uuid.UUID, actor_id: uuid.UUID
) -> EventRead:
    event = await get_event(db, event_id, lock=True)
    if event is None:
        raise HTTPException(404, "Event not found")
    await _require_owner_or_admin(db, event, actor_id)
    if event.status not in {"OPEN", "FULL"} or event.published_at is None:
        raise HTTPException(409, "Only published events can be marked completed")
    event.status = "COMPLETED"
    event.completed_at = datetime.now(UTC)
    await db.commit()
    saved = await get_event(db, event_id)
    assert saved is not None
    counts = await participant_counts(db, [event_id])
    registered_count, participated_count = counts.get(event_id, (0, 0))
    return event_read(
        saved,
        registered_count=registered_count,
        participated_count=participated_count,
    )


async def archive_event(
    db: AsyncSession, event_id: uuid.UUID, actor_id: uuid.UUID
) -> EventRead:
    event = await get_event(db, event_id, lock=True)
    if event is None:
        raise HTTPException(404, "Event not found")
    await _require_owner_or_admin(db, event, actor_id)
    effective_status = event_read(event).status
    if effective_status not in {"COMPLETED", "CANCELLED"}:
        raise HTTPException(409, "Only completed or cancelled events can be archived")
    event.status = "ARCHIVED"
    event.archived_at = datetime.now(UTC)
    await db.commit()
    saved = await get_event(db, event_id)
    assert saved is not None
    return event_read(saved)


async def delete_draft(
    db: AsyncSession, event_id: uuid.UUID, actor_id: uuid.UUID
) -> None:
    event = await get_event(db, event_id, lock=True)
    if event is None:
        raise HTTPException(404, "Event not found")
    await _require_owner_or_admin(db, event, actor_id)
    if event.status != "DRAFT":
        raise HTTPException(409, "Only event drafts can be deleted")
    await db.delete(event)
    await db.commit()
