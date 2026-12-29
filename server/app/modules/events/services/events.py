import base64
import csv
import json
import re
import textwrap
import uuid
import zipfile
import zlib
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from html import unescape
from io import BytesIO, StringIO
from pathlib import Path
from typing import Literal, cast
from urllib.parse import parse_qs, urlsplit
from zoneinfo import ZoneInfo

import qrcode
from fastapi import HTTPException
from openpyxl import Workbook, load_workbook  # type: ignore[import-untyped]
from openpyxl.utils.exceptions import (
    InvalidFileException,  # type: ignore[import-untyped]
)
from PIL import Image, ImageDraw
from sqlalchemy import case, delete, distinct, exists, func, or_, select, true, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import load_only, selectinload

from app.core.config import Settings, get_settings
from app.modules.announcements.services.sanitizer import sanitize_html
from app.modules.audit.capture import capture
from app.modules.coordinators.services.scope import (
    area_descendants,
    area_scope,
    organization_scope,
)
from app.modules.emails.services.grouping import queue_event_update_emails
from app.modules.event_types.models.event_type import EventType
from app.modules.events import repositories as repo
from app.modules.events.models import (
    Event,
    EventApprovalAction,
    EventApprovalRequest,
    EventAudienceUser,
    EventCertificate,
    EventCertificateRequest,
    EventCertificateTemplateAsset,
    EventCertificateTemplateVersion,
    EventDzongkhag,
    EventFeedback,
    EventFile,
    EventFocusArea,
    EventGnhPillar,
    EventOrganization,
    EventRegistration,
    EventReport,
    EventReportAction,
    EventReportFile,
    EventRequiredSkill,
    EventSaved,
    EventSdg,
    EventSession,
    EventSessionAttendance,
    EventSessionFile,
)
from app.modules.events.repositories import (
    event_participants,
    event_report_participant_counts,
    get_event,
    participant_counts,
    user_event_registration,
    user_registration_statuses_by_event,
    volunteer_opportunities,
)
from app.modules.events.schemas import (
    EVENT_FEEDBACK_PARAGRAPH_CHARACTER_LIMIT,
    EVENT_FEEDBACK_PARAGRAPH_WORD_LIMIT,
    EVENT_FEEDBACK_SHORT_ANSWER_CHARACTER_LIMIT,
    EVENT_FEEDBACK_SHORT_ANSWER_WORD_LIMIT,
    EventAttendanceQrCode,
    EventAttendanceQrs,
    EventAttendanceScanInput,
    EventAttendanceScanRead,
    EventAttendanceStatusRead,
    EventAttendanceUpdateInput,
    EventCancelInput,
    EventCatalogItem,
    EventCertificateTemplateInput,
    EventCertificateTemplateRead,
    EventChangeFieldRead,
    EventChangeRequestRead,
    EventChangeReviewInput,
    EventDraftInput,
    EventFeedbackInput,
    EventFeedbackQuestion,
    EventFeedbackQuestionsInput,
    EventFeedbackRead,
    EventFeedbackSummary,
    EventFileRead,
    EventMyFeedbackRead,
    EventMyParticipationRead,
    EventMyParticipationSummaryRead,
    EventOpportunityRead,
    EventRead,
    EventRegistrationRead,
    EventRegistrationResult,
    EventReportInput,
    EventReportListRead,
    EventReportRead,
    EventReportSummary,
    EventReviewInput,
    EventServiceHoursInput,
    EventSessionAttendanceRead,
    EventSessionAttendanceSummaryRead,
    EventSessionInput,
    EventSessionQrCodes,
    EventSubmissionPolicy,
    EventVolunteerDetailRead,
    EventWaitlistPromotionInput,
    EventWaitlistPromotionRead,
)
from app.modules.events.schemas.event import (
    EventReportRevisionInput,
    EventScheduleCheck,
)
from app.modules.events.services.certificate_designs import (
    INTRO as CERTIFICATE_INTRO,
)
from app.modules.events.services.certificate_designs import (
    ISSUER as CERTIFICATE_ISSUER,
)
from app.modules.events.services.certificate_designs import (
    strip_placeholders,
)
from app.modules.events.services.report_export import (
    build_event_report_docx,
)
from app.modules.events.services.scheduling import check_coordinators, schedule_conflict
from app.modules.events.services.settings import mark_finalized
from app.modules.files.constants import GENERAL_PRIVATE_IMAGE, FileStatus
from app.modules.files.models.file import File
from app.modules.files.policies.access import FileActor
from app.modules.files.services.common import capture_file
from app.modules.focus_areas.models.focus_area import FocusArea
from app.modules.gnh_pillars.models.gnh_pillar import GnhPillar
from app.modules.locations.models.country import Country
from app.modules.locations.models.location import Location
from app.modules.locations.models.location_type import LocationType
from app.modules.notifications.schemas import NotificationSend, subject_line
from app.modules.notifications.services.notifications import NotificationService
from app.modules.notifications.services.reviews import (
    mark_report_handled,
    mark_requests_handled,
    mark_review_handled,
)
from app.modules.onboarding.models import WorkflowEvent
from app.modules.onboarding.services.common import WorkflowActor, emit, mutation
from app.modules.organizations.models import OrganizationMembership
from app.modules.organizations.models.organization import Organization
from app.modules.organizations.models.organization_type import OrganizationType
from app.modules.permissions.catalog import permission_groups_for
from app.modules.permissions.models import Permission
from app.modules.roles.models import Role, RolePermission, UserRole
from app.modules.sdgs.models.sdg import Sdg
from app.modules.service_hours.models import (
    CoordinatorServiceContribution,
    ServiceHourRecord,
)
from app.modules.service_hours.services import (
    reconcile_attendance_change,
    sync_session_attendance_hours,
    verify_attendance_hours,
)
from app.modules.skills.models.skill import Skill
from app.modules.users.models import User, UserProfile, UserStatus
from app.modules.users.repositories.users import undeleted_user_exists
from app.modules.volunteers.services import eligibility
from app.shared import PaginationMeta, PaginationParams

MAX_EVENT_FILE_SIZE = 10 * 1024 * 1024
MAX_EVENT_REPORT_IMAGE_SIZE = 5 * 1024 * 1024
MAX_EVENT_SESSION_ATTENDANCE_FILES = 10

APPROVAL_REQUIRED_EVENT_FIELDS = (
    "title",
    "event_type_id",
    "start_at",
    "end_at",
    "sessions",
    "registration_closes_at",
    "timezone_name",
    "participation_format",
    "venue_name",
    "meeting_platform",
    "meeting_platform_name",
    "meeting_link",
    "capacity",
    "min_age",
    "max_age",
    "allowed_gender",
    "allowance_provided",
    "allowance_amount",
    "allowance_payment_basis",
    "visibility_scope",
    "audience_user_ids",
    "organization_ids",
    "dzongkhag_ids",
    "feedback_questions",
)
EVENT_CHANGE_FIELD_LABELS = {
    "service_hours": "Credited service hours",
    "title": "Event name",
    "event_type_id": "Event type",
    "start_at": "Start date and time",
    "end_at": "End date and time",
    "sessions": "Daily schedule",
    "registration_closes_at": "Registration deadline",
    "timezone_name": "Time zone",
    "participation_format": "Participation format",
    "venue_name": "Location",
    "meeting_platform": "Meeting platform",
    "meeting_platform_name": "Other meeting platform",
    "meeting_link": "Meeting link",
    "capacity": "Volunteer capacity",
    "min_age": "Minimum age",
    "max_age": "Maximum age",
    "allowed_gender": "Gender eligibility",
    "allowance_provided": "Volunteer allowance",
    "allowance_amount": "Allowance amount",
    "allowance_payment_basis": "Allowance basis",
    "visibility_scope": "Event audience",
    "audience_user_ids": "Individual audience",
    "organization_ids": "Organization / Institution audience",
    "dzongkhag_ids": "Dzongkhag audience",
    "feedback_questions": "Feedback questionnaire",
}

# What a registered volunteer plans around. Edits to other fields stay quiet.
VOLUNTEER_CHANGE_LABELS = {
    "start_at": "date or time",
    "end_at": "date or time",
    "sessions": "date or time",
    "timezone_name": "date or time",
    "participation_format": "place or meeting link",
    "venue_name": "place or meeting link",
    "meeting_platform": "place or meeting link",
    "meeting_platform_name": "place or meeting link",
    "meeting_link": "place or meeting link",
    "allowance_provided": "allowance",
    "allowance_amount": "allowance",
    "allowance_payment_basis": "allowance",
    "service_hours": "service hours",
    "description": "description",
    "attachment_file_ids": "attached document",
}


# Changes that can affect travel plans; these emails are not held back.
PLAN_CHANGES = {"date or time", "place or meeting link"}


def _rich_text(value: str | None) -> str | None:
    return sanitize_html(value) if value else None


def _registration_result(registration: EventRegistration) -> EventRegistrationResult:
    return EventRegistrationResult(
        id=registration.id,
        event_id=registration.event_id,
        status=cast(Literal["REGISTERED", "WAITLISTED"], registration.status),
        registered_at=registration.registered_at,
    )


async def _waitlist_position(
    db: AsyncSession, event_id: uuid.UUID, user_id: uuid.UUID
) -> int | None:
    registration = await user_event_registration(db, event_id, user_id)
    if registration is None or registration.status != "WAITLISTED":
        return None
    ahead = await db.scalar(
        select(func.count(EventRegistration.id)).where(
            EventRegistration.event_id == event_id,
            EventRegistration.status == "WAITLISTED",
            EventRegistration.waitlisted_at.is_not(None),
            (EventRegistration.waitlisted_at < registration.waitlisted_at)
            | (
                (EventRegistration.waitlisted_at == registration.waitlisted_at)
                & (EventRegistration.id < registration.id)
            ),
        )
    )
    return (ahead or 0) + 1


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
        avatar_file_id=profile.profile_image_file_id if profile else None,
        status=cast(
            Literal["REGISTERED", "WAITLISTED", "CANCELLED"], registration.status
        ),
        participation_basis=cast(
            Literal["VOLUNTEER", "STAFF"], registration.participation_basis
        ),
        attendance_status=registration.attendance_status,
        attendance_review_required=registration.attendance_review_required,
        registered_at=registration.registered_at,
        waitlisted_at=registration.waitlisted_at,
        cancelled_at=registration.cancelled_at,
        cancellation_reason=registration.cancellation_reason,
        check_in_at=registration.check_in_at,
        check_out_at=registration.check_out_at,
        session_attendance=[
            EventSessionAttendanceRead(
                session_id=row.event_session_id,
                session_date=row.session.session_date,
                session_order=row.session.session_order,
                service_hours=row.session.service_hours,
                attendance_status=row.attendance_status,
                attendance_review_required=row.attendance_review_required,
                check_in_at=row.check_in_at,
                check_out_at=row.check_out_at,
                updated_by_user_id=row.updated_by_user_id,
                review_note=row.review_note,
            )
            for row in sorted(
                registration.session_attendance,
                key=lambda item: item.session.session_order,
            )
        ],
    )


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


async def _volunteer_audience_matches(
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
    saved_ids = await repo.saved_event_ids(
        db, [event.id for event in opportunities], user_id
    )
    result = []
    for event in opportunities:
        registered_count, _ = counts.get(event.id, (0, 0))
        status = _event_status(event, registered_count)
        result.append(
            EventOpportunityRead.model_validate(
                {
                    "id": event.id,
                    "title": event.title,
                    "description": _rich_text(event.description),
                    "event_type_name": event.event_type.name,
                    "start_at": event.start_at,
                    "end_at": event.end_at,
                    "timezone_name": event.timezone_name,
                    "registration_closes_at": event.registration_closes_at,
                    "participation_format": event.participation_format,
                    "venue_name": _rich_text(event.venue_name),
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
                    "banner_image": _event_banner_read(event),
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
    if not await _volunteer_audience_matches(db, event, user_id):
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
    audience_matches = await _volunteer_audience_matches(db, event, user_id)
    registration = await user_event_registration(db, event_id, user_id)
    if not audience_matches and registration is None:
        raise HTTPException(404, "Event not found")
    needs_review = bool(
        registration
        and registration.status == "REGISTERED"
        and _volunteer_attendance_review_required(
            event, registration, datetime.now(UTC)
        )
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
        saved_feedback = await repo.get_event_feedback(db, event_id, user_id)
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
            await _waitlist_position(db, event.id, user_id)
            if registration and registration.status == "WAITLISTED"
            else None
        ),
        current_user_audience_matches=audience_matches,
        current_user_on_event_team=await repo.on_event_team(db, event, user_id),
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


async def participant_avatar_candidates(
    db: AsyncSession, event_id: uuid.UUID, actor: FileActor
):
    if not {"events.read", "registrations.read"}.issubset(actor.permissions):
        return []
    event = await get_event(db, event_id)
    if event is None:
        return []
    try:
        await require_event_visible(
            db,
            event,
            actor.user_id,
            is_admin="events.manage_all" in actor.permissions,
            can_review="events.approve" in actor.permissions,
            read_only=True,
        )
    except HTTPException as exc:
        if exc.status_code != 404:
            raise
        return []

    return (
        await db.execute(
            select(
                EventRegistration.volunteer_user_id, UserProfile.profile_image_file_id
            )
            .select_from(EventRegistration)
            .join(User, User.id == EventRegistration.volunteer_user_id)
            .join(UserProfile, UserProfile.user_id == User.id)
            .join(File, File.id == UserProfile.profile_image_file_id)
            .where(
                EventRegistration.event_id == event_id,
                EventRegistration.status == "REGISTERED",
                User.deleted_at.is_(None),
                User.status == UserStatus.ACTIVE,
                File.uploaded_by_user_id == User.id,
                File.purpose == "USER_AVATAR",
                File.status == FileStatus.READY,
                File.is_temporary.is_(False),
                File.deleted_at.is_(None),
            )
            .order_by(EventRegistration.registered_at, EventRegistration.id)
            .limit(3)
        )
    ).all()


async def require_volunteer_event_audience(
    db: AsyncSession, event: Event, user_id: uuid.UUID
) -> None:
    require_volunteer_event_visible(event)
    if not await _volunteer_audience_matches(db, event, user_id):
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


async def _require_participant(
    db: AsyncSession, event: Event, user_id: uuid.UUID, settings: Settings
) -> str:
    """Check everything personal about taking a place; return the basis to record."""
    if await repo.on_event_team(db, event, user_id):
        raise HTTPException(
            409, "You help run this event, so you can't register as a participant"
        )
    result = await eligibility.calculate(db, settings, user_id)
    if not result.eligible_for_participation or result.participation_basis is None:
        raise HTTPException(
            403,
            {
                "message": "Volunteer is not eligible to register",
                "blocking_reasons": result.blocking_reasons,
            },
        )
    if result.age is not None and (
        (event.min_age is not None and result.age < event.min_age)
        or (event.max_age is not None and result.age > event.max_age)
    ):
        raise HTTPException(422, "You do not meet this event's age requirements")
    if event.allowed_gender != "ALL":
        profile = await db.get(UserProfile, user_id)
        if not (
            profile and profile.gender and profile.gender.value == event.allowed_gender
        ):
            raise HTTPException(422, "You do not meet this event's gender requirements")
    return result.participation_basis


async def register_for_event(
    db: AsyncSession,
    event_id: uuid.UUID,
    user_id: uuid.UUID,
    *,
    settings: Settings | None = None,
    join_waitlist: bool = False,
) -> EventRegistrationResult:
    event = await get_event(db, event_id, lock=True)
    if event is None or event.published_at is None or event.cancelled_at is not None:
        raise HTTPException(404, "Event is not available for registration")
    registration = await user_event_registration(db, event_id, user_id)
    if registration and registration.status == "REGISTERED":
        if join_waitlist:
            raise HTTPException(409, "You are already registered for this event")
        return _registration_result(registration)
    if registration and registration.status == "WAITLISTED":
        if join_waitlist:
            return _registration_result(registration)
        raise HTTPException(409, "You are already on the waitlist")
    if not await _volunteer_audience_matches(db, event, user_id):
        raise HTTPException(404, "Event is not available for registration")
    now = datetime.now(UTC)
    if not event.end_at or event.end_at <= now:
        raise HTTPException(409, "Registration is closed because the event has ended")
    if event.status != "OPEN":
        raise HTTPException(404, "Event is not available for registration")
    if not event.registration_closes_at or event.registration_closes_at < now:
        raise HTTPException(409, "Registration deadline has passed")
    basis = await _require_participant(db, event, user_id, settings or get_settings())
    registered_count = await db.scalar(
        select(func.count(EventRegistration.id)).where(
            EventRegistration.event_id == event_id,
            EventRegistration.status == "REGISTERED",
        )
    )
    is_full = event.capacity is not None and (registered_count or 0) >= event.capacity
    if is_full and not join_waitlist:
        raise HTTPException(409, "This event is full")
    join_waitlist = join_waitlist and is_full
    if not join_waitlist:
        conflict = await schedule_conflict(
            db, event.id, event, user_id, personal=True, registering=True
        )
        if conflict:
            raise HTTPException(409, conflict)
    if registration:
        registration.status = "WAITLISTED" if join_waitlist else "REGISTERED"
        registration.participation_basis = basis
        registration.attendance_status = "NOT_MARKED"
        registration.attendance_review_required = False
        registration.attendance_review_resolved = False
        registration.registered_at = now
        registration.waitlisted_at = now if join_waitlist else None
        registration.cancelled_at = None
        registration.cancellation_reason = None
        registration.check_in_at = None
        registration.check_out_at = None
    else:
        registration = EventRegistration(
            event_id=event_id,
            volunteer_user_id=user_id,
            registered_at=now,
            status="WAITLISTED" if join_waitlist else "REGISTERED",
            waitlisted_at=now if join_waitlist else None,
            participation_basis=basis,
        )
        db.add(registration)
    if join_waitlist:
        await db.flush()
        await _notify_recipients(
            db,
            NotificationSend(
                type="EVENT_WAITLISTED",
                category="EVENT",
                title="Added to event waitlist",
                body=f'You joined the waitlist for "{event.title}".',
                recipient_ids=[user_id],
                channels=["IN_APP", "EMAIL"],
                email_subject=subject_line(f"You joined the waitlist: {event.title}"),
                email_body=f'You joined the waitlist for "{event.title}". We will notify you if a place opens.',
                action_path=f"/dashboard/volunteer-events/{event.id}",
                idempotency_key=f"event-waitlist:{event.id}:{user_id}:{now.isoformat()}",
            ),
            [user_id],
        )
    await db.flush()
    await capture(
        db,
        actor_user_id=user_id,
        action="EVENT_WAITLISTED" if join_waitlist else "EVENT_REGISTERED",
        entity_type="event_registration",
        entity_id=registration.id,
        changes={"event_id": str(event.id), "status": registration.status},
    )
    await db.commit()
    await db.refresh(registration)
    return _registration_result(registration)


async def _promote_next_waitlisted(
    db: AsyncSession,
    event: Event,
    settings: Settings,
    *,
    promotion_limit: int = 1,
    examined_limit: int | None = None,
) -> int:
    now = datetime.now(UTC)
    examined = 0
    promoted = 0
    while True:
        if examined_limit is not None and examined >= examined_limit:
            return promoted
        registration = await db.scalar(
            select(EventRegistration)
            .join(User, User.id == EventRegistration.volunteer_user_id)
            .where(
                User.deleted_at.is_(None),
                EventRegistration.event_id == event.id,
                EventRegistration.status == "WAITLISTED",
                EventRegistration.waitlisted_at.is_not(None),
            )
            .order_by(EventRegistration.waitlisted_at, EventRegistration.id)
            .limit(1)
            .with_for_update(of=EventRegistration)
        )
        if registration is None:
            return promoted
        examined += 1
        uid = registration.volunteer_user_id
        basis = None
        if await _volunteer_audience_matches(db, event, uid):
            try:
                basis = await _require_participant(db, event, uid, settings)
            except HTTPException:
                basis = None
        conflict = None
        if basis is not None:
            conflict = await schedule_conflict(db, event.id, event, uid)
        if basis is None or conflict:
            registration.status = "CANCELLED"
            registration.cancelled_at = now
            registration.waitlisted_at = None
            if conflict:
                await _notify_recipients(
                    db,
                    NotificationSend(
                        type="EVENT_WAITLIST_CONFLICT",
                        category="EVENT",
                        title="Waitlist place skipped",
                        body=f'You were removed from the waitlist for "{event.title}" because another event conflicts with the schedule.',
                        recipient_ids=[uid],
                        channels=["IN_APP"],
                        action_path="/dashboard/my-participation",
                        idempotency_key=f"waitlist-conflict:{registration.id}:{now.isoformat()}",
                    ),
                    [uid],
                )
            registration.cancellation_reason = (
                "Schedule conflict"
                if conflict
                else ("No longer eligible when a place became available")
            )
            await capture(
                db,
                actor_user_id=None,
                action="WAITLIST_INELIGIBLE",
                entity_type="event_registration",
                entity_id=registration.id,
                changes={"event_id": str(event.id), "status": registration.status},
                reason_code="SCHEDULE_CONFLICT" if conflict else None,
                system_name="Event waitlist",
            )
            await db.flush()
            continue
        registration.status = "REGISTERED"
        registration.participation_basis = basis
        registration.registered_at = now
        registration.waitlisted_at = None
        registration.cancelled_at = None
        registration.cancellation_reason = None
        registration.attendance_status = "NOT_MARKED"
        registration.attendance_review_required = False
        registration.attendance_review_resolved = False
        registration.check_in_at = None
        registration.check_out_at = None
        await capture(
            db,
            actor_user_id=None,
            action="WAITLIST_PROMOTED",
            entity_type="event_registration",
            entity_id=registration.id,
            changes={"event_id": str(event.id), "status": registration.status},
            system_name="Event waitlist",
        )
        await _notify_recipients(
            db,
            NotificationSend(
                type="EVENT_WAITLIST_PROMOTED",
                category="EVENT",
                title="A place opened for you",
                body=f'You are now registered for "{event.title}" from the waitlist.',
                recipient_ids=[uid],
                channels=["IN_APP", "EMAIL"],
                email_subject=subject_line(f"A place opened: {event.title}"),
                email_body=f'You are now registered for "{event.title}". Your place was confirmed from the waitlist.',
                action_path=f"/dashboard/volunteer-events/{event.id}",
                idempotency_key=f"event-waitlist-promoted:{event.id}:{registration.id}:{now.isoformat()}",
            ),
            [uid],
            urgent=True,
        )
        await db.flush()
        promoted += 1
        if promoted >= promotion_limit:
            return promoted


async def promote_waitlist_prefix(
    db: AsyncSession,
    event_id: uuid.UUID,
    actor_id: uuid.UUID,
    selection: EventWaitlistPromotionInput,
    *,
    settings: Settings | None = None,
) -> EventWaitlistPromotionRead:
    event = await get_event(db, event_id, lock=True)
    if event is None:
        raise HTTPException(404, "Event not found")
    await require_event_management_access(db, event, actor_id)
    if (
        event.status != "OPEN"
        or event.cancelled_at is not None
        or not event.published_at
        or not event.start_at
        or event.start_at <= datetime.now(UTC)
    ):
        raise HTTPException(409, "Waitlist promotion is unavailable for this event")
    count = selection.count
    prefix = (
        await db.execute(
            select(EventRegistration.id, func.count().over())
            .join(User, User.id == EventRegistration.volunteer_user_id)
            .where(
                EventRegistration.event_id == event_id,
                EventRegistration.status == "WAITLISTED",
                EventRegistration.waitlisted_at.is_not(None),
                User.deleted_at.is_(None),
            )
            .order_by(EventRegistration.waitlisted_at, EventRegistration.id)
            .limit(count + 1)
        )
    ).all()
    if (
        len(prefix) < count
        or prefix[0][0] != selection.first_id
        or prefix[0][1] != selection.expected_total
    ):
        raise HTTPException(409, "The waitlist changed. Review the queue again.")
    registered = await db.scalar(
        select(func.count(EventRegistration.id)).where(
            EventRegistration.event_id == event.id,
            EventRegistration.status == "REGISTERED",
        )
    )
    registered = registered or 0
    increase = selection.increase_capacity
    if increase:
        if (
            event.capacity != increase.expected_capacity
            or registered != increase.expected_registered
        ):
            raise HTTPException(
                409, "Capacity or registrations changed. Review the waitlist again."
            )
        if any(
            request.request_type == "CHANGE" and request.status == "PENDING"
            for request in event.approval_requests
        ):
            raise HTTPException(
                409, "Resolve the pending event changes before increasing capacity."
            )
        if event.approval_status == "APPROVED":
            raise HTTPException(
                409, "Request a capacity increase through Edit event for approval."
            )
        if registered + count > 50000:
            raise HTTPException(409, "Event capacity cannot exceed 50,000.")
    available = (
        count
        if event.capacity is None or increase
        else min(count, max(0, event.capacity - registered))
    )
    promoted = (
        await _promote_next_waitlisted(
            db,
            event,
            settings or get_settings(),
            promotion_limit=available,
            examined_limit=count,
        )
        if available
        else 0
    )
    # Grow only for eligible registrations that need a new place.
    if (
        increase
        and event.capacity is not None
        and registered + promoted > event.capacity
    ):
        previous_capacity = event.capacity
        event.capacity = registered + promoted
        await capture(
            db,
            actor_user_id=actor_id,
            action="WAITLIST_CAPACITY_INCREASED",
            entity_type="event",
            entity_id=event.id,
            changes={
                "previous_capacity": previous_capacity,
                "capacity": event.capacity,
                "promoted_count": promoted,
            },
        )
    # A confirmed increase may continue even when this batch fills the event.
    next_id = (
        prefix[count][0]
        if len(prefix) > count
        and (
            increase or event.capacity is None or registered + promoted < event.capacity
        )
        else None
    )
    result = EventWaitlistPromotionRead(
        promoted_count=promoted, next_id=next_id, capacity=event.capacity
    )
    await db.commit()
    return result


async def cancel_my_registration(
    db: AsyncSession,
    event_id: uuid.UUID,
    user_id: uuid.UUID,
    reason: str | None,
    *,
    settings: Settings | None = None,
) -> None:
    event = await get_event(db, event_id, lock=True)
    if event is None:
        raise HTTPException(404, "Event not found")
    registration = await user_event_registration(db, event_id, user_id)
    if registration is None:
        raise HTTPException(404, "Registration not found")
    if registration.status == "CANCELLED":
        return
    was_registered = registration.status == "REGISTERED"
    if was_registered and not reason:
        raise HTTPException(
            422, "A reason is required to withdraw a confirmed registration"
        )
    if event.start_at and event.start_at <= datetime.now(UTC):
        raise HTTPException(
            409, "Registration cannot be cancelled after the event starts"
        )
    registration.status = "CANCELLED"
    registration.cancelled_at = datetime.now(UTC)
    registration.cancellation_reason = reason
    registration.waitlisted_at = None
    await db.flush()
    if was_registered and event.status == "OPEN" and event.cancelled_at is None:
        await _promote_next_waitlisted(db, event, settings or get_settings())
    await capture(
        db,
        actor_user_id=user_id,
        action="REGISTRATION_CANCELLED",
        entity_type="event_registration",
        entity_id=registration.id,
        changes={"event_id": str(event.id), "status": registration.status},
    )
    await db.commit()


async def list_event_participants(
    db: AsyncSession,
    event: Event,
    pagination,
    *,
    search: str | None,
    attendance_status: str | None,
    registration_status: str | None,
    session_id: uuid.UUID | None,
):
    if session_id is not None and session_id not in {
        session.id for session in event.sessions
    }:
        raise HTTPException(404, "Event session not found")
    await _refresh_completed_attendance(db, event)
    registrations, meta = await event_participants(
        db,
        event.id,
        pagination,
        search=search,
        attendance_status=attendance_status,
        registration_status=registration_status,
        session_id=session_id,
    )
    return [_participant_read(row) for row in registrations], meta


async def export_event_participants(
    db: AsyncSession,
    event: Event,
    *,
    file_format: Literal["csv", "xlsx"],
    search: str | None,
    attendance_status: str | None,
    registration_status: str | None,
    session_id: uuid.UUID | None,
) -> bytes:
    """Export every roster row matching the participant list filters."""
    if session_id is not None and session_id not in {
        session.id for session in event.sessions
    }:
        raise HTTPException(404, "Event session not found")
    await _refresh_completed_attendance(db, event)

    participants: list[EventRegistrationRead] = []
    page = 1
    while True:
        page_rows, meta = await event_participants(
            db,
            event.id,
            PaginationParams(page=page, page_size=100),
            search=search,
            attendance_status=attendance_status,
            registration_status=registration_status,
            session_id=session_id,
        )
        participants.extend(_participant_read(row) for row in page_rows)
        if not meta.has_next:
            break
        page += 1

    sessions = sorted(event.sessions, key=lambda item: item.session_order)
    if session_id is not None:
        sessions = [item for item in sessions if item.id == session_id]
    headers = [
        "Registration ID",
        "Volunteer",
        "Email",
        "Phone",
        "Registration status",
        "Session",
        "Session date",
        "Attendance status",
        "Needs review",
        "Check-in time",
        "Check-out time",
        "Credited volunteer hours",
        "Coordinator note",
    ]
    rows: list[list[str]] = []
    for participant in participants:
        attendance_by_session = {
            item.session_id: item for item in participant.session_attendance
        }
        participant_sessions: list[EventSession | None] = (
            list(sessions) if sessions else [None]
        )
        for session in participant_sessions:
            attendance_item = (
                attendance_by_session.get(session.id) if session is not None else None
            )
            rows.append(
                [
                    str(participant.id),
                    participant.volunteer_name,
                    participant.email,
                    participant.phone or "",
                    _display_enum(participant.status),
                    (
                        f"Day {session.session_order + 1}"
                        if session is not None
                        else "Event"
                    ),
                    session.session_date.isoformat() if session is not None else "",
                    _display_enum(
                        attendance_item.attendance_status
                        if attendance_item
                        else (
                            participant.attendance_status
                            if session is None
                            else "NOT_MARKED"
                        )
                    )
                    if participant.status == "REGISTERED"
                    else "",
                    "Yes"
                    if (
                        attendance_item.attendance_review_required
                        if attendance_item
                        else participant.attendance_review_required
                        if session is None
                        else False
                    )
                    else "No",
                    attendance_item.check_in_at.isoformat()
                    if attendance_item and attendance_item.check_in_at
                    else participant.check_in_at.isoformat()
                    if session is None and participant.check_in_at
                    else "",
                    attendance_item.check_out_at.isoformat()
                    if attendance_item and attendance_item.check_out_at
                    else participant.check_out_at.isoformat()
                    if session is None and participant.check_out_at
                    else "",
                    str(session.service_hours)
                    if session is not None
                    else str(event.service_hours or ""),
                    attendance_item.review_note
                    if attendance_item and attendance_item.review_note
                    else "",
                ]
            )

    if file_format == "csv":
        output = StringIO(newline="")
        writer = csv.writer(output)
        writer.writerow(headers)
        writer.writerows(
            [
                [
                    f"\t{value}"
                    if value.lstrip().startswith(("=", "+", "-", "@"))
                    else value
                    for value in row
                ]
                for row in rows
            ]
        )
        return ("\ufeff" + output.getvalue()).encode("utf-8")

    workbook = Workbook(write_only=True)
    sheet = workbook.create_sheet("Attendance")
    sheet.append(headers)
    for row in rows:
        sheet.append([_spreadsheet_safe(value) for value in row])
    output_bytes = BytesIO()
    workbook.save(output_bytes)
    return output_bytes.getvalue()


def _display_enum(value: str) -> str:
    return value.replace("_", " ").title()


def _spreadsheet_safe(value: str) -> str:
    return f"\t{value}" if value.lstrip().startswith(("=", "+", "-", "@")) else value


def parse_event_attendance_import(
    content: bytes, filename: str
) -> list[tuple[uuid.UUID, str, str | None]]:
    """Read a bounded CSV/XLSX attendance sheet; IDs and status are explicit columns."""
    if not content or len(content) > 5 * 1024 * 1024:
        raise HTTPException(413, "Choose an attendance file no larger than 5 MB")
    extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    try:
        if extension == "csv":
            text = content.decode("utf-8-sig")
            reader = csv.DictReader(StringIO(text))
            if not reader.fieldnames:
                raise ValueError
            normalized_headers = {
                str(header or "").strip().casefold(): header
                for header in reader.fieldnames
            }
            registration_header = normalized_headers.get("registration id")
            status_header = normalized_headers.get("attendance status")
            note_header = normalized_headers.get("coordinator note")
            if registration_header is None or status_header is None:
                raise HTTPException(
                    422,
                    "The sheet needs Registration ID and Attendance status columns",
                )
            records = []
            for row in reader:
                records.append(
                    (
                        row.get(registration_header),
                        row.get(status_header),
                        row.get(note_header) if note_header else None,
                    )
                )
                if len(records) > 5000:
                    raise HTTPException(
                        413, "An attendance sheet can contain up to 5,000 rows"
                    )
        elif extension == "xlsx":
            with zipfile.ZipFile(BytesIO(content)) as archive:
                entries = archive.infolist()
                names = {entry.filename for entry in entries}
                if (
                    len(entries) > 100
                    or sum(entry.file_size for entry in entries) > 20 * 1024 * 1024
                    or "[Content_Types].xml" not in names
                    or "xl/workbook.xml" not in names
                    or any(
                        name.lower().startswith("xl/externallinks/") for name in names
                    )
                    or any(name.lower().endswith("vbaproject.bin") for name in names)
                ):
                    raise ValueError
            workbook = load_workbook(BytesIO(content), read_only=True, data_only=True)
            sheet = workbook.active
            if sheet.max_row is not None and sheet.max_row > 5001:
                workbook.close()
                raise HTTPException(
                    413, "An attendance sheet can contain up to 5,000 rows"
                )
            if sheet.max_column is not None and sheet.max_column > 30:
                workbook.close()
                raise HTTPException(422, "The attendance sheet has too many columns")
            iterator = sheet.iter_rows(values_only=True)
            headers = next(iterator, None)
            normalized_header_indexes = {
                str(header or "").strip().casefold(): index
                for index, header in enumerate(headers or ())
            }
            registration_index = normalized_header_indexes.get("registration id")
            status_index = normalized_header_indexes.get("attendance status")
            note_index = normalized_header_indexes.get("coordinator note")
            if registration_index is None or status_index is None:
                raise HTTPException(
                    422,
                    "The sheet needs Registration ID and Attendance status columns",
                )
            records = []
            for row in iterator:
                records.append(
                    (
                        row[registration_index]
                        if registration_index < len(row)
                        else None,
                        row[status_index] if status_index < len(row) else None,
                        row[note_index]
                        if note_index is not None and note_index < len(row)
                        else None,
                    )
                )
                if len(records) > 5000:
                    raise HTTPException(
                        413, "An attendance sheet can contain up to 5,000 rows"
                    )
            workbook.close()
        else:
            raise HTTPException(415, "Choose a CSV or Excel (.xlsx) attendance file")
    except HTTPException:
        raise
    except (
        csv.Error,
        UnicodeDecodeError,
        ValueError,
        TypeError,
        KeyError,
        zipfile.BadZipFile,
        InvalidFileException,
        OSError,
    ):
        raise HTTPException(422, "The attendance file could not be read") from None

    parsed: list[tuple[uuid.UUID, str, str | None]] = []
    seen_ids: set[uuid.UUID] = set()
    for row_number, (raw_id, raw_status, raw_note) in enumerate(records, start=2):
        status = str(raw_status or "").strip().replace(" ", "_").upper()
        if status in {"", "NOT_MARKED"}:
            continue
        try:
            registration_id = uuid.UUID(str(raw_id).strip())
        except (ValueError, TypeError, AttributeError):
            raise HTTPException(
                422, f"Invalid Registration ID on row {row_number}"
            ) from None
        if status not in {"PRESENT", "ABSENT"}:
            raise HTTPException(
                422,
                f"Row {row_number}: Attendance status must be Present or Absent",
            )
        if registration_id in seen_ids:
            raise HTTPException(422, f"Registration ID is repeated on row {row_number}")
        note = str(raw_note or "").strip() or None
        if note and (len(note) < 3 or len(note) > 2000):
            raise HTTPException(
                422,
                f"Row {row_number}: Coordinator note must contain 3 to 2,000 characters",
            )
        seen_ids.add(registration_id)
        parsed.append((registration_id, status, note))
        if len(parsed) > 5000:
            raise HTTPException(413, "An attendance sheet can contain up to 5,000 rows")
    if not parsed:
        raise HTTPException(422, "The attendance sheet has no rows to import")
    return parsed


async def import_event_attendance(
    db: AsyncSession,
    event: Event,
    rows: list[tuple[uuid.UUID, str, str | None]],
    actor_id: uuid.UUID,
    *,
    session_id: uuid.UUID | None,
) -> dict[str, int | uuid.UUID | None]:
    if event.published_at is None:
        raise HTTPException(
            409, "Attendance can only be recorded for a published event"
        )
    session = None
    if event.sessions:
        if session_id is None:
            raise HTTPException(422, "Choose one event day before importing attendance")
        session = await db.scalar(
            select(EventSession)
            .where(EventSession.id == session_id, EventSession.event_id == event.id)
            .with_for_update()
        )
        if session is None:
            raise HTTPException(404, "Event session not found")
    elif session_id is not None:
        raise HTTPException(422, "This event has no daily attendance sessions")

    registration_ids = [registration_id for registration_id, _, _ in rows]
    registrations = list(
        await db.scalars(
            select(EventRegistration)
            .where(
                EventRegistration.event_id == event.id,
                EventRegistration.id.in_(registration_ids),
                EventRegistration.status == "REGISTERED",
                undeleted_user_exists(EventRegistration.volunteer_user_id),
            )
            .order_by(EventRegistration.volunteer_user_id)
            .with_for_update()
        )
    )
    if len(registrations) != len(registration_ids):
        raise HTTPException(
            409,
            "A row refers to someone who is no longer registered for this event. Refresh the roster and try again.",
        )
    decisions = {
        registration_id: (action, note) for registration_id, action, note in rows
    }
    status = event_read(event).status
    if status not in {"OPEN", "FULL", "COMPLETED"}:
        raise HTTPException(409, "Attendance is closed for this event")

    changed_ids: list[uuid.UUID] = []
    attendance_by_registration: dict[uuid.UUID, EventSessionAttendance] = {}
    if session is not None:
        now = datetime.now(UTC)
        if now < session.start_at:
            raise HTTPException(409, "This event day has not started yet")
        if any(action == "ABSENT" for _, action, _ in rows) and now < session.end_at:
            raise HTTPException(
                409, "Volunteers can be marked absent after this event day ends"
            )
        attendance_rows = list(
            await db.scalars(
                select(EventSessionAttendance)
                .where(
                    EventSessionAttendance.event_session_id == session.id,
                    EventSessionAttendance.registration_id.in_(registration_ids),
                )
                .with_for_update()
            )
        )
        attendance_by_registration = {
            item.registration_id: item for item in attendance_rows
        }
        for registration in registrations:
            action, note = decisions[registration.id]
            attendance = attendance_by_registration.get(registration.id)
            if attendance is None:
                attendance = EventSessionAttendance(
                    event_id=session.event_id,
                    event_session_id=session.id,
                    registration_id=registration.id,
                )
                db.add(attendance)
            if (
                attendance.attendance_status != action
                or attendance.attendance_review_required
                or attendance.review_note != note
            ):
                changed_ids.append(registration.id)
            attendance.attendance_status = action
            attendance.attendance_review_required = False
            attendance.updated_by_user_id = actor_id
            attendance.review_note = note
            await sync_session_attendance_hours(db, event, registration, actor_id)
            await _sync_session_attendance_summary(db, event, registration, actor_id)
    else:
        for registration in registrations:
            action, _ = decisions[registration.id]
            if (
                registration.attendance_status != action
                or registration.attendance_review_required
            ):
                changed_ids.append(registration.id)
            await _mark_single_day_attendance(db, event, registration, action, actor_id)

    if changed_ids:
        present = sum(
            decisions[identifier][0] == "PRESENT" for identifier in changed_ids
        )
        await capture(
            db,
            actor_user_id=actor_id,
            action="ATTENDANCE_IMPORTED",
            entity_type="event",
            entity_id=event.id,
            target={"name": event.title},
            changes={
                "count": len(changed_ids),
                "session_id": str(session_id) if session_id else None,
                "present_count": present,
                "absent_count": len(changed_ids) - present,
                "registration_ids": [str(i) for i in changed_ids],
            },
        )
    await db.commit()
    return {
        "updated_count": len(rows),
        "present_count": sum(action == "PRESENT" for _, action, _ in rows),
        "absent_count": sum(action == "ABSENT" for _, action, _ in rows),
        "session_id": session.id if session else None,
    }


async def event_session_attendance_summary(
    db: AsyncSession, event: Event, session_id: uuid.UUID
) -> EventSessionAttendanceSummaryRead:
    if session_id not in {session.id for session in event.sessions}:
        raise HTTPException(404, "Event session not found")
    await _refresh_completed_attendance(db, event)
    summary = await repo.event_session_attendance_summary(db, event.id, session_id)
    return EventSessionAttendanceSummaryRead.model_validate(summary)


def require_records_not_finalized(event: Event) -> None:
    if event.status == "ARCHIVED":
        raise HTTPException(
            409,
            "This event's records are finalized. Attendance can no longer be changed.",
        )


async def remove_event_session_attendance_file(
    db: AsyncSession,
    session_id: uuid.UUID,
    file_id: uuid.UUID,
    event: Event,
    actor_id: uuid.UUID,
) -> None:
    link = await db.scalar(
        select(EventSessionFile)
        .where(
            EventSessionFile.event_session_id == session_id,
            EventSessionFile.file_id == file_id,
        )
        .with_for_update()
    )
    if link is None:
        raise HTTPException(404, "Attendance file not found")
    await db.delete(link)
    await capture(
        db,
        actor_user_id=actor_id,
        action="ATTENDANCE_FILE_REMOVED",
        entity_type="event",
        entity_id=event.id,
        target={"name": event.title},
        changes={"session_id": str(session_id), "file_id": str(file_id)},
    )
    await db.commit()


async def read_event_participant(
    db: AsyncSession, event: Event, registration_id: uuid.UUID
) -> EventRegistrationRead:
    await _refresh_completed_attendance(db, event)
    registration = await repo.event_participant(db, event.id, registration_id)
    if registration is None:
        raise HTTPException(404, "Event participant not found")
    return _participant_read(registration)


async def _flag_missing_checkouts_for_review(db: AsyncSession, event: Event) -> None:
    """Materialize unresolved attendance in the caller's transaction."""
    if event.cancelled_at is not None or event.attendance_finalized_at is not None:
        return
    previous_status = event.status
    event.attendance_finalized_at = datetime.now(UTC)
    if event.status == "OPEN":
        event.status = "COMPLETED"
    if event.completed_at is None:
        event.completed_at = event.end_at
    await capture(
        db,
        actor_user_id=None,
        system_name="Event completion",
        action="EVENT_COMPLETED",
        entity_type="event",
        entity_id=event.id,
        target={"name": event.title},
        changes={
            "before": {"status": previous_status},
            "after": {"status": event.status},
        },
    )
    registration = EventRegistration
    attendance = EventSessionAttendance
    registered = (
        registration.event_id == event.id,
        registration.status == "REGISTERED",
        undeleted_user_exists(registration.volunteer_user_id),
    )
    if not event.sessions:
        await db.execute(
            update(registration)
            .where(
                *registered,
                registration.attendance_review_resolved.is_(False),
                registration.attendance_review_required.is_(False),
                registration.attendance_status != "ABSENT",
                registration.check_out_at.is_(None),
            )
            .values(attendance_status="NOT_MARKED", attendance_review_required=True)
        )
        return

    # Fill gaps and mark incomplete check-ins in one statement. The unique key
    # keeps this safe to repeat and the conflict predicate preserves decisions.
    insert_attendance = insert(attendance).from_select(
        [
            "id",
            "event_id",
            "event_session_id",
            "registration_id",
            "attendance_review_required",
        ],
        select(
            func.gen_random_uuid(),
            registration.event_id,
            EventSession.id,
            registration.id,
            true(),
        )
        .join(EventSession, EventSession.event_id == registration.event_id)
        .where(*registered),
        include_defaults=False,
    )
    await db.execute(
        insert_attendance.on_conflict_do_update(
            constraint="uq_session_attendance_registration",
            set_={"attendance_review_required": True},
            where=(
                (attendance.attendance_status == "NOT_MARKED")
                & attendance.attendance_review_required.is_(False)
            ),
        )
    )
    unresolved = exists().where(
        attendance.registration_id == registration.id,
        attendance.attendance_review_required.is_(True),
    )
    present = exists().where(
        attendance.registration_id == registration.id,
        attendance.attendance_status == "PRESENT",
    )
    status = case((present, "PRESENT"), (unresolved, "NOT_MARKED"), else_="ABSENT")
    await db.execute(
        update(registration)
        .where(
            *registered,
            or_(
                registration.attendance_status.is_distinct_from(status),
                registration.attendance_review_required.is_distinct_from(unresolved),
                registration.attendance_review_resolved.is_distinct_from(~unresolved),
            ),
        )
        .values(
            attendance_status=status,
            attendance_review_required=unresolved,
            attendance_review_resolved=~unresolved,
        )
        .execution_options(synchronize_session=False)
    )


async def _refresh_completed_attendance(db: AsyncSession, event: Event) -> None:
    if (
        event.attendance_finalized_at is not None
        or event.cancelled_at is not None
        or _event_status(event, 0) != "COMPLETED"
    ):
        return
    # Use the same event-first lock order as staff corrections, QR and issuance.
    locked = await get_event(db, event.id, lock=True)
    if locked is not None and _event_status(locked, 0) == "COMPLETED":
        await _flag_missing_checkouts_for_review(db, locked)
    await db.commit()


async def finalize_due_event_attendance(db: AsyncSession, *, limit: int = 20) -> int:
    """Finalize a bounded batch. PostgreSQL assigns work between concurrent ticks."""
    due = list(
        await db.scalars(
            select(Event)
            .where(
                Event.attendance_finalized_at.is_(None),
                Event.published_at.is_not(None),
                Event.cancelled_at.is_(None),
                Event.status.in_(("OPEN", "COMPLETED")),
                Event.end_at <= datetime.now(UTC),
            )
            .options(selectinload(Event.sessions))
            .order_by(Event.end_at, Event.id)
            .limit(limit)
            .with_for_update(skip_locked=True)
        )
    )
    for event in due:
        await _flag_missing_checkouts_for_review(db, event)
    await db.commit()
    return len(due)


def _volunteer_attendance_review_required(
    event: Event, registration: EventRegistration, now: datetime
) -> bool:
    if registration.attendance_review_required:
        return True
    if (
        event.end_at is None
        or event.end_at > now
        or registration.attendance_review_resolved
    ):
        return False
    if event.sessions:
        return True
    return (
        registration.attendance_status != "ABSENT" and registration.check_out_at is None
    )


async def update_participant_attendance(
    db: AsyncSession,
    event: Event,
    registration_id: uuid.UUID,
    data: EventAttendanceUpdateInput,
    actor_id: uuid.UUID,
) -> EventRegistrationRead:
    if event.published_at is None:
        raise HTTPException(
            409, "Attendance can only be recorded for a published event"
        )
    registration = await db.scalar(
        select(EventRegistration)
        .where(
            EventRegistration.id == registration_id,
            EventRegistration.event_id == event.id,
            EventRegistration.status == "REGISTERED",
            undeleted_user_exists(EventRegistration.volunteer_user_id),
        )
        .with_for_update()
    )
    if registration is None:
        raise HTTPException(404, "Registered participant not found")
    effective_status = event_read(event).status
    if effective_status not in {"OPEN", "FULL", "COMPLETED"}:
        raise HTTPException(409, "Attendance is closed for this event")
    if effective_status == "COMPLETED" and data.action not in {"PRESENT", "ABSENT"}:
        raise HTTPException(409, "Choose present or absent after the event ends")
    if event.sessions:
        if data.session_id is None:
            raise HTTPException(422, "Choose the event day to update attendance")
        if data.action not in {"PRESENT", "ABSENT", "NOT_MARKED"}:
            raise HTTPException(422, "Use the session QR codes to record check-in/out")
        session = await db.scalar(
            select(EventSession)
            .where(
                EventSession.id == data.session_id,
                EventSession.event_id == event.id,
            )
            .with_for_update()
        )
        if session is None:
            raise HTTPException(404, "Event session not found")
        now = datetime.now(UTC)
        if data.action in {"PRESENT", "ABSENT"} and now < session.start_at:
            raise HTTPException(409, "This event day has not started yet")
        if data.action == "ABSENT" and now < session.end_at:
            raise HTTPException(
                409, "Mark a volunteer absent after this event day ends"
            )
        attendance = await db.scalar(
            select(EventSessionAttendance)
            .where(
                EventSessionAttendance.event_session_id == session.id,
                EventSessionAttendance.registration_id == registration.id,
            )
            .with_for_update()
        )
        if attendance is None:
            attendance = EventSessionAttendance(
                event_id=session.event_id,
                event_session_id=session.id,
                registration_id=registration.id,
            )
            db.add(attendance)
            await db.flush()
        previous = attendance.attendance_status
        changed = (
            previous != data.action
            or attendance.review_note != data.note
            or attendance.attendance_review_required != (data.action == "NOT_MARKED")
        )
        attendance.attendance_status = data.action
        attendance.attendance_review_required = data.action == "NOT_MARKED"
        attendance.updated_by_user_id = actor_id
        attendance.review_note = data.note
        await sync_session_attendance_hours(db, event, registration, actor_id)
        await _sync_session_attendance_summary(db, event, registration, actor_id)
        if changed:
            await capture(
                db,
                actor_user_id=actor_id,
                entity_type="event_registration",
                entity_id=registration.id,
                action="ATTENDANCE_UPDATED",
                changes={
                    "event_id": str(event.id),
                    "session_id": str(data.session_id) if data.session_id else None,
                    "from": previous,
                    "to": data.action,
                },
            )
        return await _save_attendance_result(db, event, registration)
    if data.session_id is not None:
        raise HTTPException(422, "This event has no daily attendance sessions")
    previous = registration.attendance_status
    changed = previous != data.action or registration.attendance_review_required != (
        data.action == "NOT_MARKED"
    )
    if data.action in {"CHECK_IN", "CHECK_OUT"}:
        _, changed = await _record_attendance_scan(
            db, event, registration, None, data.action, actor_id
        )
    else:
        await _mark_single_day_attendance(
            db, event, registration, data.action, actor_id
        )
    if changed:
        await capture(
            db,
            actor_user_id=actor_id,
            entity_type="event_registration",
            entity_id=registration.id,
            action="ATTENDANCE_UPDATED",
            changes={
                "event_id": str(event.id),
                "session_id": str(data.session_id) if data.session_id else None,
                "from": previous,
                "to": registration.attendance_status,
                "type": data.action,
            },
        )
    return await _save_attendance_result(db, event, registration)


async def _save_attendance_result(
    db: AsyncSession, event: Event, registration: EventRegistration
) -> EventRegistrationRead:
    refreshed = await repo.event_participant(db, event.id, registration.id)
    if refreshed is None:
        raise HTTPException(404, "Event participant not found")
    result = _participant_read(refreshed)
    await db.commit()
    return result


async def _mark_single_day_attendance(
    db: AsyncSession,
    event: Event,
    registration: EventRegistration,
    action: str,
    actor_id: uuid.UUID,
) -> None:
    now = datetime.now(UTC)
    if event.start_at is None or now < event.start_at:
        raise HTTPException(409, "This event has not started yet")
    if action == "ABSENT" and (event.end_at is None or now < event.end_at):
        raise HTTPException(409, "Mark a volunteer absent after the event ends")
    if action == "PRESENT":
        await verify_attendance_hours(db, event, registration, actor_id)
    else:
        await reconcile_attendance_change(db, registration, action, actor_id)
    registration.attendance_status = action
    registration.attendance_review_required = action == "NOT_MARKED"
    registration.attendance_review_resolved = (
        not registration.attendance_review_required
    )
    registration.attendance_updated_by_user_id = actor_id


async def bulk_update_participant_attendance(
    db: AsyncSession,
    event: Event,
    registration_ids: list[uuid.UUID],
    action: Literal["PRESENT", "ABSENT"],
    actor_id: uuid.UUID,
    session_id: uuid.UUID | None = None,
) -> list[uuid.UUID]:
    session = None
    if event.sessions:
        if session_id is None:
            raise HTTPException(422, "Choose the event day to update attendance")
        session = await db.scalar(
            select(EventSession)
            .where(
                EventSession.id == session_id,
                EventSession.event_id == event.id,
            )
            .with_for_update()
        )
        if session is None:
            raise HTTPException(404, "Event session not found")
    elif session_id is not None:
        raise HTTPException(422, "This event has no daily attendance sessions")
    if event.published_at is None:
        raise HTTPException(
            409, "Attendance can only be recorded for a published event"
        )
    if len(set(registration_ids)) != len(registration_ids):
        raise HTTPException(422, "Each participant can only be selected once")
    registrations = list(
        (
            await db.scalars(
                select(EventRegistration)
                .where(
                    EventRegistration.event_id == event.id,
                    EventRegistration.id.in_(registration_ids),
                    EventRegistration.status == "REGISTERED",
                    undeleted_user_exists(EventRegistration.volunteer_user_id),
                )
                .order_by(EventRegistration.volunteer_user_id)
                .with_for_update()
            )
        ).all()
    )
    if len(registrations) != len(registration_ids):
        raise HTTPException(
            409,
            "Some selected participants are no longer registered. Refresh the roster and try again.",
        )
    effective_status = event_read(event).status
    if effective_status not in {"OPEN", "FULL", "COMPLETED"}:
        raise HTTPException(409, "Attendance is closed for this event")
    changed_ids: list[str] = []
    if session is not None:
        now = datetime.now(UTC)
        if now < session.start_at:
            raise HTTPException(409, "This event day has not started yet")
        if action == "ABSENT" and now < session.end_at:
            raise HTTPException(
                409, "Mark a volunteer absent after this event day ends"
            )

        attendance_rows = list(
            await db.scalars(
                select(EventSessionAttendance)
                .where(
                    EventSessionAttendance.event_session_id == session.id,
                    EventSessionAttendance.registration_id.in_(registration_ids),
                )
                .with_for_update()
            )
        )
        attendance_by_registration = {
            row.registration_id: row for row in attendance_rows
        }
        for registration in registrations:
            attendance = attendance_by_registration.get(registration.id)
            if attendance is None:
                attendance = EventSessionAttendance(
                    event_id=session.event_id,
                    event_session_id=session.id,
                    registration_id=registration.id,
                )
                db.add(attendance)
            if (
                attendance.attendance_status != action
                or attendance.attendance_review_required
                or attendance.review_note is not None
            ):
                changed_ids.append(str(registration.id))
            attendance.attendance_status = action
            attendance.attendance_review_required = False
            attendance.updated_by_user_id = actor_id
            attendance.review_note = None
            await sync_session_attendance_hours(db, event, registration, actor_id)
            await _sync_session_attendance_summary(db, event, registration, actor_id)
    else:
        for registration in registrations:
            if (
                registration.attendance_status != action
                or registration.attendance_review_required
            ):
                changed_ids.append(str(registration.id))
            await _mark_single_day_attendance(db, event, registration, action, actor_id)
    if changed_ids:
        await capture(
            db,
            actor_user_id=actor_id,
            action="ATTENDANCE_BULK_UPDATED",
            entity_type="event",
            entity_id=event.id,
            target={"name": event.title},
            changes={
                "status": action,
                "session_id": str(session_id) if session_id else None,
                "count": len(changed_ids),
                "registration_ids": changed_ids,
            },
        )
    await db.commit()
    return registration_ids


def _pdf_literal(value: str) -> str:
    safe_value = value.encode("cp1252", "replace").decode("cp1252")
    return (
        "("
        + safe_value.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        + ")"
    )


_ATTENDANCE_QR_COLOR = "#C2410C"
_ATTENDANCE_QR_BORDER_COLOR = "#FFD5AA"
_ATTENDANCE_QR_LOGO = Path(__file__).resolve().parents[1] / "vmis-logo.png"


def _branded_attendance_qr(qr: qrcode.QRCode) -> Image.Image:
    matrix = qr.get_matrix()
    module_size = 10
    side = len(matrix) * module_size
    image = Image.new("RGB", (side, side), "white")
    draw = ImageDraw.Draw(image)
    border = qr.border
    finder_starts = (
        (border, border),
        (len(matrix) - border - 7, border),
        (border, len(matrix) - border - 7),
    )
    for row_index, row in enumerate(matrix):
        for column, is_dark in enumerate(row):
            if not is_dark:
                continue
            in_finder = any(
                start_x <= column < start_x + 7 and start_y <= row_index < start_y + 7
                for start_x, start_y in finder_starts
            )
            x = column * module_size
            y = row_index * module_size
            draw.rectangle(
                (x, y, x + module_size - 1, y + module_size - 1),
                fill=_ATTENDANCE_QR_COLOR if in_finder else "#171717",
            )

    badge_size = round((len(matrix) - 2 * border) * module_size * 0.15)
    badge_left = (side - badge_size) // 2
    badge_top = (side - badge_size) // 2
    draw.rounded_rectangle(
        (
            badge_left,
            badge_top,
            badge_left + badge_size,
            badge_top + badge_size,
        ),
        radius=badge_size // 7,
        fill="white",
        outline=_ATTENDANCE_QR_BORDER_COLOR,
        width=max(2, module_size // 3),
    )
    with Image.open(_ATTENDANCE_QR_LOGO) as source:
        logo = source.convert("RGBA")
    logo.thumbnail((round(badge_size * 0.82), round(badge_size * 0.82)))
    image.paste(
        logo,
        ((side - logo.width) // 2, (side - logo.height) // 2),
        logo,
    )
    draw.rounded_rectangle(
        (2, 2, side - 3, side - 3),
        radius=module_size * 2,
        outline=_ATTENDANCE_QR_BORDER_COLOR,
        width=2,
    )
    return image


def _attendance_qr_pdf(
    image: Image.Image,
    label: str,
    event: Event,
    session: EventSession | None = None,
) -> str:
    page_width, page_height = 612, 792
    code_size = 370
    left = (page_width - code_size) / 2
    bottom = 170
    commands = ["1 1 1 rg", f"0 0 {page_width} {page_height} re f", "0 0 0 rg"]

    title_font_size = (
        24 if len(event.title) <= 40 else 20 if len(event.title) <= 75 else 16
    )
    title_width = 42 if title_font_size == 24 else 54 if title_font_size == 20 else 68
    title_lines = textwrap.wrap(
        event.title, width=title_width, break_long_words=True, break_on_hyphens=False
    ) or [event.title]
    y = 754.0
    for line in title_lines[:4]:
        x = max(36, (page_width - len(line) * title_font_size * 0.52) / 2)
        commands.append(
            f"BT /F2 {title_font_size} Tf {x:.2f} {y:.2f} Td {_pdf_literal(line)} Tj ET"
        )
        y -= title_font_size + 5

    timezone = ZoneInfo(event.timezone_name)

    def format_event_time(value: datetime | None) -> str:
        if value is None:
            return "Not set"
        return (
            value.astimezone(timezone)
            .strftime("%d %b %Y, %I:%M %p %Z")
            .replace(" 0", " ")
        )

    session_start = session.start_at if session else event.start_at
    session_end = session.end_at if session else event.end_at
    credited_hours = session.service_hours if session else event.service_hours
    if credited_hours is not None:
        duration_hours = credited_hours
        unit = "hour" if duration_hours == 1 else "hours"
        hours_label = f"{duration_hours:g} {unit}"
    elif session_start is not None and session_end is not None:
        duration_minutes = max(
            0, round((session_end - session_start).total_seconds() / 60)
        )
        scheduled_hours = duration_minutes / 60
        unit = "hour" if scheduled_hours == 1 else "hours"
        hours_label = f"{scheduled_hours:g} {unit}"
    else:
        hours_label = "Not set"

    hours_line = f"Scheduled volunteer hours: {hours_label}"
    x = max(36, (page_width - len(hours_line) * 14 * 0.52) / 2)
    commands.append(
        f"BT /F2 14 Tf {x:.2f} {y - 4:.2f} Td {_pdf_literal(hours_line)} Tj ET"
    )
    y -= 27
    if session is not None:
        session_heading = (
            f"Day {session.session_order + 1} · {session.session_date.isoformat()}"
        )
        x = max(36, (page_width - len(session_heading) * 12 * 0.5) / 2)
        commands.append(
            f"BT /F2 12 Tf {x:.2f} {y:.2f} Td {_pdf_literal(session_heading)} Tj ET"
        )
        y -= 19
    for line in (
        f"Starts: {format_event_time(session_start)}",
        f"Ends: {format_event_time(session_end)}",
    ):
        x = max(36, (page_width - len(line) * 12 * 0.5) / 2)
        commands.append(f"BT /F1 12 Tf {x:.2f} {y:.2f} Td {_pdf_literal(line)} Tj ET")
        y -= 19

    action_label = f"{label} QR code"
    action_y = max(558, min(590, y - 18))
    x = max(36, (page_width - len(action_label) * 16 * 0.52) / 2)
    commands.append(
        f"BT /F2 16 Tf {x:.2f} {action_y:.2f} Td {_pdf_literal(action_label)} Tj ET"
    )
    footer = "Scan with the VMIS application."
    footer_x = (page_width - len(footer) * 10 * 0.5) / 2
    commands.append(
        f"q {code_size} 0 0 {code_size} {left:.2f} {bottom:.2f} cm /Im1 Do Q"
    )
    commands.extend(
        [f"BT /F1 10 Tf {footer_x:.2f} 105 Td {_pdf_literal(footer)} Tj ET"]
    )
    stream = "\n".join(commands).encode("cp1252", "replace")
    image_data = zlib.compress(image.convert("RGB").tobytes())
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R /F2 6 0 R >> /XObject << /Im1 7 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
        b"<< /Length "
        + str(len(stream)).encode("ascii")
        + b" >>\nstream\n"
        + stream
        + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>",
        (
            f"<< /Type /XObject /Subtype /Image /Width {image.width} /Height {image.height} "
            f"/ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /FlateDecode "
            f"/Length {len(image_data)} >>\nstream\n"
        ).encode("ascii")
        + image_data
        + b"\nendstream",
    ]
    pdf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for index, body in enumerate(objects, start=1):
        offsets.append(len(pdf))
        pdf.extend(f"{index} 0 obj\n".encode("ascii"))
        pdf.extend(body)
        pdf.extend(b"\nendobj\n")
    xref_offset = len(pdf)
    pdf.extend(f"xref\n0 {len(offsets)}\n".encode("ascii"))
    pdf.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        pdf.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    pdf.extend(
        f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_offset}\n%%EOF\n".encode(
            "ascii"
        )
    )
    return "data:application/pdf;base64," + base64.b64encode(pdf).decode("ascii")


def _attendance_qr_code(
    event: Event, action: str, session: EventSession | None = None
) -> EventAttendanceQrCode:
    header = 2 | (1 if action == "CHECK_OUT" else 0) | (4 if session else 0)
    token_data = bytes([header]) + event.id.bytes
    if session is not None:
        token_data += session.id.bytes
    token = base64.urlsafe_b64encode(token_data).decode("ascii").rstrip("=")
    attendance_url = (
        f"{get_settings().frontend_url.rstrip('/')}/dashboard/volunteer-events/"
        f"{event.id}?a={token}"
    )
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_H)
    qr.add_data(attendance_url)
    qr.make(fit=True)
    image = _branded_attendance_qr(qr)
    image_bytes = BytesIO()
    image.save(image_bytes, format="PNG")
    data_url = "data:image/png;base64," + base64.b64encode(
        image_bytes.getvalue()
    ).decode("ascii")
    return EventAttendanceQrCode(
        payload=attendance_url,
        image_data_url=data_url,
        pdf_data_url=_attendance_qr_pdf(
            image, action.replace("_", " ").title(), event, session
        ),
    )


def get_attendance_qrs(event: Event) -> EventAttendanceQrs:
    if event.status not in {"OPEN", "FULL", "COMPLETED"} or event.published_at is None:
        raise HTTPException(
            409,
            "Attendance QR codes are available for published events",
        )
    sessions = [
        EventSessionQrCodes(
            session_id=session.id,
            session_date=session.session_date,
            check_in=_attendance_qr_code(event, "CHECK_IN", session),
            check_out=_attendance_qr_code(event, "CHECK_OUT", session),
        )
        for session in event.sessions
    ]
    return EventAttendanceQrs(
        event_id=event.id,
        check_in=sessions[0].check_in
        if sessions
        else _attendance_qr_code(event, "CHECK_IN", None),
        check_out=sessions[0].check_out
        if sessions
        else _attendance_qr_code(event, "CHECK_OUT", None),
        sessions=sessions,
    )


async def _sync_session_attendance_summary(
    db: AsyncSession,
    event: Event,
    registration: EventRegistration,
    actor_id: uuid.UUID,
) -> None:
    rows = list(
        await db.scalars(
            select(EventSessionAttendance)
            .where(
                EventSessionAttendance.registration_id == registration.id,
                EventSessionAttendance.event_session_id.in_(
                    [session.id for session in event.sessions]
                ),
            )
            .with_for_update()
        )
    )
    present = any(row.attendance_status == "PRESENT" for row in rows)
    all_resolved = len(rows) == len(event.sessions) and all(
        row.attendance_status in {"PRESENT", "ABSENT"}
        and not row.attendance_review_required
        for row in rows
    )
    registration.attendance_status = (
        "PRESENT" if present else "ABSENT" if all_resolved else "NOT_MARKED"
    )
    registration.attendance_review_required = any(
        row.attendance_review_required for row in rows
    )
    registration.attendance_review_resolved = all_resolved
    registration.check_in_at = min(
        (row.check_in_at for row in rows if row.check_in_at is not None),
        default=None,
    )
    registration.check_out_at = max(
        (row.check_out_at for row in rows if row.check_out_at is not None),
        default=None,
    )
    registration.attendance_updated_by_user_id = actor_id


async def get_my_event_attendance_status(
    db: AsyncSession,
    event_id: uuid.UUID,
    session_id: uuid.UUID | None,
    user_id: uuid.UUID,
) -> EventAttendanceStatusRead:
    event = await get_event(db, event_id)
    if event is None or event.published_at is None or event.cancelled_at is not None:
        raise HTTPException(404, "Published event not found")
    registration = await user_event_registration(db, event.id, user_id)
    if registration is None or registration.status != "REGISTERED":
        raise HTTPException(403, "Register for this event to view attendance")

    if event.sessions:
        if session_id is None:
            raise HTTPException(409, "Choose the event day to view attendance")
        event_session = next(
            (item for item in event.sessions if item.id == session_id), None
        )
        if event_session is None:
            raise HTTPException(404, "Event day not found")
        attendance = await db.scalar(
            select(EventSessionAttendance).where(
                EventSessionAttendance.event_session_id == event_session.id,
                EventSessionAttendance.registration_id == registration.id,
            )
        )
        return EventAttendanceStatusRead(
            event_id=event.id,
            event_title=event.title,
            attendance_status=(
                cast(
                    Literal["NOT_MARKED", "PRESENT", "ABSENT"],
                    attendance.attendance_status,
                )
                if attendance
                else "NOT_MARKED"
            ),
            attendance_review_required=bool(
                attendance and attendance.attendance_review_required
            ),
            check_in_at=attendance.check_in_at if attendance else None,
            check_out_at=attendance.check_out_at if attendance else None,
            session_id=event_session.id,
            session_date=event_session.session_date,
        )

    if session_id is not None:
        raise HTTPException(422, "This event does not have separate event days")
    return EventAttendanceStatusRead(
        event_id=event.id,
        event_title=event.title,
        attendance_status=cast(
            Literal["NOT_MARKED", "PRESENT", "ABSENT"], registration.attendance_status
        ),
        attendance_review_required=registration.attendance_review_required,
        check_in_at=registration.check_in_at,
        check_out_at=registration.check_out_at,
    )


async def scan_event_attendance(
    db: AsyncSession, data: EventAttendanceScanInput, user_id: uuid.UUID
) -> EventAttendanceScanRead:
    try:
        raw_payload = data.qr_payload
        if raw_payload.startswith(("https://", "http://")):
            parsed_url = urlsplit(raw_payload)
            expected_origin = urlsplit(get_settings().frontend_url)
            if (
                parsed_url.scheme != expected_origin.scheme
                or parsed_url.netloc != expected_origin.netloc
            ):
                raise ValueError
            route_match = re.fullmatch(
                r"/dashboard/volunteer-events/([0-9a-f-]{36})/?",
                parsed_url.path,
                flags=re.IGNORECASE,
            )
            query = parse_qs(parsed_url.query)
            compact = query.get("a", [None])[0]
            encoded = query.get("attendance", [""])[0]
            if route_match is None or not (compact or encoded):
                raise ValueError
            if compact:
                if (
                    re.fullmatch(r"[A-Za-z0-9_-]{23}|[A-Za-z0-9_-]{44}", compact)
                    is None
                ):
                    raise ValueError
                token_data = base64.urlsafe_b64decode(
                    compact + "=" * ((4 - len(compact) % 4) % 4)
                )
                header = token_data[0]
                if header not in {2, 3, 6, 7} or len(token_data) != (
                    33 if header & 4 else 17
                ):
                    raise ValueError
                compact_payload = {
                    "type": "VMIS_EVENT_ATTENDANCE",
                    "version": 1,
                    "event_id": str(uuid.UUID(bytes=token_data[1:17])),
                    "action": "CHECK_OUT" if header & 1 else "CHECK_IN",
                }
                if header & 4:
                    compact_payload["session_id"] = str(
                        uuid.UUID(bytes=token_data[17:33])
                    )
                raw_payload = json.dumps(compact_payload)
            else:
                raw_payload = base64.urlsafe_b64decode(
                    encoded + "=" * ((4 - len(encoded) % 4) % 4)
                ).decode("utf-8")
        else:
            route_match = None
        payload = json.loads(raw_payload)
        if not isinstance(payload, dict):
            raise TypeError
        event_id = uuid.UUID(payload["event_id"])
        if route_match is not None and route_match.group(1).lower() != str(event_id):
            raise ValueError
        action = payload["action"]
        session_id = (
            uuid.UUID(payload["session_id"]) if payload.get("session_id") else None
        )
        if (
            payload.get("type") != "VMIS_EVENT_ATTENDANCE"
            or payload.get("version") != 1
        ):
            raise ValueError
        if action not in {"CHECK_IN", "CHECK_OUT"}:
            raise ValueError
    except (AttributeError, KeyError, TypeError, ValueError):
        raise HTTPException(422, "Invalid event attendance QR code") from None

    event = await get_event(db, event_id, lock=True)
    if event is None or event.published_at is None or event.cancelled_at is not None:
        raise HTTPException(404, "Published event not found")
    session = None
    if event.sessions:
        if session_id is None:
            raise HTTPException(409, "Use the QR code for this event day")
        session = await db.scalar(
            select(EventSession)
            .where(EventSession.id == session_id, EventSession.event_id == event.id)
            .with_for_update()
        )
        if session is None:
            raise HTTPException(422, "This QR code is not for an event session")
    else:
        if session_id is not None:
            raise HTTPException(422, "This QR code is not for this event")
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
    attendance, changed = await _record_attendance_scan(
        db, event, registration, session, action, user_id, self_scan=True
    )
    if changed:
        await capture(
            db,
            actor_user_id=user_id,
            action="ATTENDANCE_SCANNED",
            entity_type="event_registration",
            entity_id=registration.id,
            changes={
                "type": action,
                "session_id": str(session.id) if session else None,
            },
        )
        await db.commit()
    return EventAttendanceScanRead(
        event_id=event.id,
        event_title=event.title,
        action=action,
        attendance_status=cast(
            Literal["NOT_MARKED", "PRESENT", "ABSENT"], attendance.attendance_status
        ),
        attendance_review_required=attendance.attendance_review_required,
        check_in_at=attendance.check_in_at,
        check_out_at=attendance.check_out_at,
        session_id=session.id if session else None,
        session_date=session.session_date if session else None,
    )


async def _record_attendance_scan(
    db: AsyncSession,
    event: Event,
    registration: EventRegistration,
    session: EventSession | None,
    action: str,
    actor_id: uuid.UUID,
    *,
    self_scan: bool = False,
) -> tuple[EventRegistration | EventSessionAttendance, bool]:
    attendance: EventRegistration | EventSessionAttendance | None = registration
    if session is not None:
        attendance = await db.scalar(
            select(EventSessionAttendance)
            .where(
                EventSessionAttendance.event_session_id == session.id,
                EventSessionAttendance.registration_id == registration.id,
            )
            .with_for_update()
        )
    check_in = action == "CHECK_IN"
    if attendance is not None:
        recorded_at = attendance.check_in_at if check_in else attendance.check_out_at
        if recorded_at is not None:
            return attendance, False

    now = datetime.now(UTC)
    schedule = session if session is not None else event
    volunteer_checkout = self_scan and not check_in
    if (
        (
            event.status not in {"OPEN", "FULL"}
            and not (volunteer_checkout and event.status == "COMPLETED")
        )
        or schedule.start_at is None
        or schedule.end_at is None
    ):
        raise HTTPException(409, "Attendance scanning is unavailable for this event")
    opens_at = schedule.start_at
    if self_scan:
        opens_at -= timedelta(minutes=30 if check_in else 60)
    closes_at = schedule.end_at + timedelta(hours=3 if volunteer_checkout else 0)
    if not opens_at <= now <= closes_at:
        raise HTTPException(409, "Outside the attendance scanning window")
    # Completion flags missing check-outs for review. A late scan still needs review.
    pending_checkout = (
        volunteer_checkout
        and now >= schedule.end_at
        and attendance is not None
        and attendance.check_in_at is not None
        and attendance.attendance_status == "NOT_MARKED"
    )
    if attendance is not None and (
        (attendance.attendance_review_required and not pending_checkout)
        or (
            attendance.attendance_status != "NOT_MARKED"
            if session is not None
            else registration.attendance_review_resolved
        )
    ):
        raise HTTPException(409, "A coordinator has already reviewed this attendance")
    if not check_in and (attendance is None or attendance.check_in_at is None):
        raise HTTPException(409, "Record check-in for this day before check-out")
    if attendance is None:
        assert session is not None
        attendance = EventSessionAttendance(
            event_id=session.event_id,
            event_session_id=session.id,
            registration_id=registration.id,
        )
        db.add(attendance)
    if check_in:
        attendance.check_in_at = now
    else:
        attendance.check_out_at = now
        attendance.attendance_review_required = self_scan
        if not self_scan:
            attendance.attendance_status = "PRESENT"
    if session is not None:
        assert isinstance(attendance, EventSessionAttendance)
        attendance.updated_by_user_id = actor_id
        if not check_in and not self_scan:
            await sync_session_attendance_hours(db, event, registration, actor_id)
        await _sync_session_attendance_summary(db, event, registration, actor_id)
    else:
        registration.attendance_updated_by_user_id = actor_id
        if not check_in and not self_scan:
            registration.attendance_review_resolved = True
            await verify_attendance_hours(db, event, registration, actor_id)
    return attendance, True


_TEMPLATE_LIST_COLUMNS = (
    EventCertificateTemplateVersion.id,
    EventCertificateTemplateVersion.version,
    EventCertificateTemplateVersion.kind,
    EventCertificateTemplateVersion.template_name,
    EventCertificateTemplateVersion.design,
    EventCertificateTemplateVersion.schema_version,
    EventCertificateTemplateVersion.certificate_title,
    EventCertificateTemplateVersion.participation_text,
    EventCertificateTemplateVersion.show_event_date,
    EventCertificateTemplateVersion.show_event_type,
    EventCertificateTemplateVersion.show_hours,
    EventCertificateTemplateVersion.signature_blocks,
    EventCertificateTemplateVersion.is_active,
    EventCertificateTemplateVersion.created_at,
)


def _certificate_template_read(
    template: EventCertificateTemplateVersion, *, in_use: bool = False
) -> EventCertificateTemplateRead:
    legacy = template.schema_version != 2
    # Older templates used merge fields such as {{volunteer_cid}}, which the
    # fixed designs never fill in; drop them so a copy can be saved as is.
    statement = strip_placeholders(template.participation_text or "")
    return EventCertificateTemplateRead.model_validate(
        {
            "id": template.id,
            "version": template.version,
            "kind": template.kind,
            "template_name": template.template_name,
            "design": None if legacy else template.design,
            "title": template.certificate_title,
            "statement": statement[:197] + "…" if len(statement) > 200 else statement,
            "show_event_date": template.show_event_date,
            "show_event_type": template.show_event_type,
            "show_hours": template.show_hours,
            "signatories": [
                {
                    "name": block.get("name", "").strip(),
                    "title": block.get("title", ""),
                    "file_id": None if legacy else block.get("file_id"),
                }
                for block in template.signature_blocks or []
                if block.get("name", "").strip()
            ],
            "is_legacy": legacy,
            "is_active": template.is_active,
            "is_in_use": in_use,
            "created_at": template.created_at,
        }
    )


async def list_certificate_templates(
    db: AsyncSession,
) -> list[EventCertificateTemplateRead]:
    # Summaries only: legacy versions can hold large inline images and documents.
    rows = await db.scalars(
        select(EventCertificateTemplateVersion)
        .options(load_only(*_TEMPLATE_LIST_COLUMNS))
        .order_by(EventCertificateTemplateVersion.version.desc())
    )
    templates = list(rows)
    referenced_ids = set(
        await db.scalars(
            select(Event.certificate_template_version_id)
            .where(Event.certificate_template_version_id.is_not(None))
            .union(
                select(EventCertificate.template_version_id),
                select(EventCertificateRequest.template_version_id).where(
                    EventCertificateRequest.template_version_id.is_not(None)
                ),
            ),
        )
    )
    return [
        _certificate_template_read(template, in_use=template.id in referenced_ids)
        for template in templates
    ]


async def get_certificate_template(
    db: AsyncSession, template_id: uuid.UUID
) -> EventCertificateTemplateVersion:
    template = await db.scalar(
        select(EventCertificateTemplateVersion)
        .options(load_only(*_TEMPLATE_LIST_COLUMNS))
        .where(EventCertificateTemplateVersion.id == template_id)
    )
    if template is None:
        raise HTTPException(404, "Certificate template version not found")
    return template


async def active_template_for_preview(
    db: AsyncSession, kind: str = "EVENT"
) -> EventCertificateTemplateVersion:
    template = await db.scalar(
        select(EventCertificateTemplateVersion)
        .options(load_only(*_TEMPLATE_LIST_COLUMNS))
        .where(
            EventCertificateTemplateVersion.is_active.is_(True),
            EventCertificateTemplateVersion.kind == kind,
        )
    )
    if template is None or template.schema_version != 2:
        raise HTTPException(404, "No active certificate template is available")
    return template


async def create_certificate_template_version(
    db: AsyncSession,
    data: EventCertificateTemplateInput,
    actor_id: uuid.UUID,
    image_digests: dict[uuid.UUID, str],
) -> EventCertificateTemplateRead:
    await _lock_certificate_templates(db)
    latest = await db.scalar(select(func.max(EventCertificateTemplateVersion.version)))
    signatories = []
    for signatory in data.signatories:
        block = {"name": signatory.name, "title": signatory.title}
        if signatory.file_id is not None:
            block["file_id"] = str(signatory.file_id)
            block["sha256"] = image_digests[signatory.file_id]
        signatories.append(block)
    template = EventCertificateTemplateVersion(
        version=(latest or 0) + 1,
        schema_version=2,
        kind=data.kind,
        design=data.design,
        template_name=data.template_name,
        # Fixed branding columns kept for the schema; the design supplies these.
        brand_label=CERTIFICATE_ISSUER,
        intro_text=CERTIFICATE_INTRO,
        accent_color="#C2410C",
        text_color="#29231D",
        font_family="SERIF",
        orientation="LANDSCAPE",
        certificate_title=data.title,
        participation_text=data.statement,
        signature_blocks=signatories,
        show_event_date=data.show_event_date,
        show_event_type=data.show_event_type,
        show_hours=data.show_hours,
        show_certificate_number=True,
        is_active=False,
        created_by_user_id=actor_id,
        assets=[
            EventCertificateTemplateAsset(file_id=file_id)
            for file_id in sorted(image_digests)
        ],
    )
    db.add(template)
    try:
        await db.flush()
        await capture(
            db,
            actor_user_id=actor_id,
            action="CERTIFICATE_TEMPLATE_CREATED",
            entity_type="event_certificate_template",
            entity_id=template.id,
            target={"name": f"Certificate template v{template.version}"},
            changes={"version": template.version, "is_active": template.is_active},
        )
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            409, "Another template version was saved. Refresh and try again."
        ) from None
    await db.refresh(template)
    return _certificate_template_read(template)


async def activate_certificate_template_version(
    db: AsyncSession, template_id: uuid.UUID, actor_id: uuid.UUID
) -> EventCertificateTemplateRead:
    await _lock_certificate_templates(db)
    template = await db.get(
        EventCertificateTemplateVersion,
        template_id,
        with_for_update=True,
        options=[load_only(*_TEMPLATE_LIST_COLUMNS)],
    )
    if template is None:
        raise HTTPException(404, "Certificate template version not found")
    if template.schema_version != 2:
        raise HTTPException(
            422,
            "Older template versions are kept for issued certificates only. Save a new version to use it.",
        )
    if not template.is_active:
        active_templates = await db.scalars(
            select(EventCertificateTemplateVersion)
            .options(load_only(*_TEMPLATE_LIST_COLUMNS))
            .where(
                EventCertificateTemplateVersion.is_active.is_(True),
                EventCertificateTemplateVersion.kind == template.kind,
            )
            .with_for_update()
        )
        for active in active_templates:
            active.is_active = False
        await db.flush()
        template.is_active = True
        await capture(
            db,
            actor_user_id=actor_id,
            action="CERTIFICATE_TEMPLATE_ACTIVATED",
            entity_type="event_certificate_template",
            entity_id=template.id,
            target={"name": f"Certificate template v{template.version}"},
            changes={"version": template.version, "is_active": template.is_active},
        )
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            409, "Another template was activated. Refresh and try again."
        ) from None
    await db.refresh(template)
    return _certificate_template_read(template)


async def delete_certificate_template_version(
    db: AsyncSession, template_id: uuid.UUID, actor_id: uuid.UUID
) -> None:
    await _lock_certificate_templates(db)
    template = await db.get(
        EventCertificateTemplateVersion, template_id, with_for_update=True
    )
    if template is None:
        raise HTTPException(404, "Certificate template version not found")
    if template.is_active:
        raise HTTPException(
            409, "The template in use for new certificates cannot be deleted"
        )
    in_use = await db.scalar(
        select(Event.id)
        .where(Event.certificate_template_version_id == template_id)
        .union(
            select(EventCertificate.id).where(
                EventCertificate.template_version_id == template_id
            ),
            select(EventCertificateRequest.id).where(
                EventCertificateRequest.template_version_id == template_id
            ),
        )
        .limit(1)
    )
    if in_use is not None:
        raise HTTPException(
            409, "This version is used by issued certificates and cannot be deleted."
        )
    await capture(
        db,
        actor_user_id=actor_id,
        action="CERTIFICATE_TEMPLATE_DELETED",
        entity_type="event_certificate_template",
        entity_id=template.id,
        target={"name": f"Certificate template v{template.version}"},
        changes={"version": template.version, "is_active": template.is_active},
    )
    await db.delete(template)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            409, "This version is already in use and cannot be deleted."
        ) from None


async def _lock_certificate_templates(db: AsyncSession) -> None:
    # One database transaction lock serializes version allocation and activation
    # across API processes, including when no version exists yet.
    await db.execute(select(func.pg_advisory_xact_lock(0x564D495343455254)))


def _revision_action(report: EventReport) -> str | None:
    return "WITHDRAW" if report.status == "SUBMITTED" else None


def event_report_read(report: EventReport) -> EventReportRead:
    return EventReportRead.model_validate(
        {
            "id": report.id,
            "event_id": report.event_id,
            "submitted_by_user_id": report.submitted_by_user_id,
            "event_summary": sanitize_html(report.event_summary),
            "results_challenges": sanitize_html(report.results_challenges),
            "activity_partners": sanitize_html(report.activity_partners),
            "activity_key_outcomes": sanitize_html(report.activity_key_outcomes),
            "initiative_name": sanitize_html(report.initiative_name),
            "initiative_objective": sanitize_html(report.initiative_objective),
            "initiative_outcome": sanitize_html(report.initiative_outcome),
            "initiative_value_addition": sanitize_html(
                report.initiative_value_addition
            ),
            "initiative_status": report.initiative_status,
            "initiative_ydf_alignment": sanitize_html(report.initiative_ydf_alignment),
            "challenges_risks": sanitize_html(report.challenges_risks),
            "opportunities": sanitize_html(report.opportunities),
            "upcoming_plans": sanitize_html(report.upcoming_plans),
            "testimonials": sanitize_html(report.testimonials),
            "media_links": sanitize_html(report.media_links),
            "funds_raised": report.funds_raised,
            "funds_received": report.funds_received,
            "expenditure": report.expenditure,
            "balance": report.funds_raised + report.funds_received - report.expenditure,
            "submitted_at": report.submitted_at,
            "last_edited_at": report.last_edited_at,
            "resubmitted_at": report.resubmitted_at,
            "revision_action": _revision_action(report),
            "is_revision": bool(report.returned_from_stage or report.resubmitted_at),
            "status": report.status,
            "workflow_stage": report.workflow_stage,
            "review_comment": report.review_comment,
            "attachments": [
                {
                    "id": link.file.id,
                    "original_filename": link.file.original_filename,
                    "mime_type": link.file.detected_mime_type or link.file.mime_type,
                    "size_bytes": link.file.size_bytes,
                }
                for link in report.attachments
                if link.file.deleted_at is None
            ],
        }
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
        overall_rating=feedback.overall_rating,
        organization_rating=feedback.organization_rating,
        relevance_rating=feedback.relevance_rating,
        safety_rating=feedback.safety_rating,
        custom_answers=feedback.custom_answers or {},
        submitted_at=feedback.submitted_at,
    )


def _legacy_feedback_rating(
    questions: list[EventFeedbackQuestion], answers: dict[str, object], index: int
) -> int | None:
    question_id = f"00000000-0000-4000-8000-{index:012d}"
    question = next((item for item in questions if str(item.id) == question_id), None)
    value = answers.get(question_id)
    if (
        question is None
        or question.response_type != "RATING"
        or question.rating_max > 5
    ):
        return None
    return value if type(value) is int else None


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
                timezone_name=registration.event.timezone_name,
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
        needs_review = _volunteer_attendance_review_required(event, registration, now)
        items.append(
            EventMyParticipationRead(
                event_id=event.id,
                registration_status=registration.status,
                event_title=event.title,
                event_description=_rich_text(event.description),
                event_type_name=event.event_type.name,
                event_start_at=event.start_at,
                event_end_at=event.end_at,
                timezone_name=event.timezone_name,
                venue_name=_rich_text(event.venue_name or event.address),
                capacity=event.capacity,
                registered_count=registered_count,
                event_status=status,
                banner_image=_event_banner_read(event),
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
    upcoming, awaiting = await repo.my_participation_summary(
        db, user_id, datetime.now(UTC)
    )
    return EventMyParticipationSummaryRead(
        upcoming_events=upcoming,
        attendance_days_awaiting_confirmation=awaiting,
    )


async def _visible_feedback_event(
    db: AsyncSession, event_id: uuid.UUID, actor_id: uuid.UUID
) -> Event:
    event = await get_event(db, event_id)
    if event is None:
        raise HTTPException(404, "Event not found")
    is_admin, can_review = await event_visibility_context(db, actor_id)
    await require_event_visible(
        db, event, actor_id, is_admin=is_admin, can_review=can_review
    )
    return event


def _feedback_questions(event: Event) -> list[EventFeedbackQuestion]:
    return [
        EventFeedbackQuestion.model_validate(item)
        for item in event.feedback_questions or []
    ]


def _feedback_rating_id(event: Event) -> uuid.UUID | None:
    return next(
        (
            question.id
            for question in _feedback_questions(event)
            if question.response_type == "RATING"
        ),
        None,
    )


async def list_event_feedback(
    db: AsyncSession,
    event_id: uuid.UUID,
    actor_id: uuid.UUID,
    pagination: PaginationParams,
    *,
    search: str | None = None,
    rating: int | None = None,
    has_comment: bool = False,
    sort_by: str = "newest",
):
    event = await _visible_feedback_event(db, event_id, actor_id)
    feedback_rows, meta = await repo.list_event_feedback(
        db,
        event_id,
        pagination,
        search=search,
        rating=rating,
        has_comment=has_comment,
        sort_by=sort_by,
        rating_question_id=_feedback_rating_id(event),
    )
    return [event_feedback_read(row) for row in feedback_rows], meta


async def _event_feedback_summary(
    db: AsyncSession, event: Event
) -> EventFeedbackSummary:
    question_configs = {
        str(question.id): (
            question.response_type,
            question.options,
            question.rating_max,
        )
        for question in _feedback_questions(event)
    }
    return EventFeedbackSummary.model_validate(
        await repo.summarize_event_feedback(db, event.id, question_configs)
    )


async def summarize_event_feedback(
    db: AsyncSession, event_id: uuid.UUID, actor_id: uuid.UUID
) -> EventFeedbackSummary:
    return await _event_feedback_summary(
        db, await _visible_feedback_event(db, event_id, actor_id)
    )


def _get_feedback_question(
    event: Event, question_id: uuid.UUID
) -> EventFeedbackQuestion:
    for question in _feedback_questions(event):
        if question.id == question_id:
            return question
    raise HTTPException(404, "Feedback question not found")


async def list_event_feedback_answers(
    db: AsyncSession,
    event_id: uuid.UUID,
    actor_id: uuid.UUID,
    pagination: PaginationParams,
    *,
    question_id: uuid.UUID,
    search: str | None,
    sort_by: Literal["newest", "oldest"],
):
    event = await _visible_feedback_event(db, event_id, actor_id)
    question = _get_feedback_question(event, question_id)
    if question.response_type not in {"SHORT_TEXT", "LONG_TEXT"}:
        raise HTTPException(422, "Choose a written feedback question")
    return await repo.list_event_feedback_answers(
        db,
        event.id,
        pagination,
        question_id=question.id,
        answer_search=search,
        sort_by=sort_by,
    )


def _feedback_export_answer(question: EventFeedbackQuestion, answer: object) -> str:
    if answer is None:
        return ""
    if isinstance(answer, bool):
        return "Yes" if answer else "No"
    if isinstance(answer, list):
        return "; ".join(str(option) for option in answer)
    if question.response_type == "RATING":
        return f"{answer}/{question.rating_max}"
    return str(answer)


async def export_event_feedback(
    db: AsyncSession,
    event_id: uuid.UUID,
    actor_id: uuid.UUID,
    *,
    file_format: Literal["csv", "xlsx"],
    view: Literal["summary", "question", "individual"],
    question_id: uuid.UUID | None,
    search: str | None,
    rating: int | None,
    has_comment: bool,
    sort_by: str,
) -> tuple[str, bytes]:
    event = await _visible_feedback_event(db, event_id, actor_id)
    if view == "summary":
        summary = await _event_feedback_summary(db, event)
        headers = ["Question", "Answer format", "Answered", "Option", "Responses"]
        rows = [
            [
                question.prompt,
                _display_enum(question.response_type),
                str(result.answered_count),
                option,
                str(count),
            ]
            for question in _feedback_questions(event)
            if not search or search.strip().casefold() in question.prompt.casefold()
            for result in [summary.questions[str(question.id)]]
            for option, count in (
                result.option_counts or {"": result.answered_count}
            ).items()
        ]
    else:
        if view == "question":
            if question_id is None:
                raise HTTPException(422, "Choose a feedback question to export")
            questions = [_get_feedback_question(event, question_id)]
            feedback_rows = await repo.list_all_event_feedback(
                db,
                event.id,
                question_id=question_id,
                answer_search=search,
                sort_by=sort_by,
            )
        else:
            questions = _feedback_questions(event)
            feedback_rows = await repo.list_all_event_feedback(
                db,
                event.id,
                search=search,
                rating=rating,
                has_comment=has_comment,
                sort_by=sort_by,
                rating_question_id=_feedback_rating_id(event),
            )
        individual = view == "individual"
        headers = [
            "Volunteer",
            "Submitted at",
            *(
                f"Question {index + 1}: {question.prompt}"
                if individual
                else question.prompt
                for index, question in enumerate(questions)
            ),
        ]
        if individual:
            headers.append("Additional comment")
        rows = []
        for row in feedback_rows:
            feedback = event_feedback_read(row)
            values = [
                feedback.volunteer_name,
                feedback.submitted_at.isoformat(),
                *(
                    _feedback_export_answer(
                        question, feedback.custom_answers.get(str(question.id))
                    )
                    for question in questions
                ),
            ]
            if individual:
                values.append(feedback.content or "")
            rows.append(values)

    if file_format == "csv":
        output = StringIO(newline="")
        writer = csv.writer(output)
        writer.writerow([_spreadsheet_safe(value) for value in headers])
        writer.writerows([_spreadsheet_safe(value) for value in row] for row in rows)
        return event.title, output.getvalue().encode("utf-8-sig")

    workbook = Workbook(write_only=True)
    sheet = workbook.create_sheet(view.title())
    sheet.freeze_panes = "A2"
    for row in [headers, *rows]:
        sheet.append(
            [
                _spreadsheet_safe(re.sub(r"[\x00-\x08\x0b-\x0c\x0e-\x1f]", "", value))
                for value in row
            ]
        )
    output_bytes = BytesIO()
    workbook.save(output_bytes)
    return event.title, output_bytes.getvalue()


async def delete_event_feedback(
    db: AsyncSession, event_id: uuid.UUID, actor_id: uuid.UUID
) -> int:
    event = await get_event(db, event_id, lock=True)
    if event is None:
        raise HTTPException(404, "Event not found")
    await _require_owner_or_admin(db, event, actor_id)
    result = await db.execute(
        delete(EventFeedback)
        .where(EventFeedback.event_id == event_id)
        .returning(EventFeedback.id)
    )
    count = len(result.scalars().all())
    if count:
        await capture(
            db,
            actor_user_id=actor_id,
            action="EVENT_FEEDBACK_CLEARED",
            entity_type="event",
            entity_id=event.id,
            target={"name": event.title},
            changes={"deleted_count": count},
        )
    await db.commit()
    return count


async def delete_event_feedback_response(
    db: AsyncSession,
    event_id: uuid.UUID,
    feedback_id: uuid.UUID,
    actor_id: uuid.UUID,
) -> None:
    event = await get_event(db, event_id, lock=True)
    if event is None:
        raise HTTPException(404, "Event not found")
    await _require_owner_or_admin(db, event, actor_id)
    deleted_id = await db.scalar(
        delete(EventFeedback)
        .where(EventFeedback.event_id == event_id, EventFeedback.id == feedback_id)
        .returning(EventFeedback.id)
    )
    if deleted_id is None:
        raise HTTPException(404, "Feedback response not found")
    await capture(
        db,
        actor_user_id=actor_id,
        action="EVENT_FEEDBACK_DELETED",
        entity_type="event",
        entity_id=event.id,
        target={"name": event.title},
        changes={"target_id": str(feedback_id)},
    )
    await db.commit()


async def feedback_questions_locked(db: AsyncSession, event_id: uuid.UUID) -> bool:
    return bool(
        await db.scalar(
            select(func.count(EventFeedback.id)).where(
                EventFeedback.event_id == event_id
            )
        )
    )


async def update_feedback_questions(
    db: AsyncSession,
    event_id: uuid.UUID,
    data: EventFeedbackQuestionsInput,
    actor_id: uuid.UUID,
) -> EventRead:
    event = await get_event(db, event_id, lock=True)
    if event is None:
        raise HTTPException(404, "Event not found")
    await _require_owner_or_admin(db, event, actor_id)
    if event.status in {"DRAFT", "REJECTED", "CANCELLED", "ARCHIVED"}:
        raise HTTPException(
            409, "Feedback questions cannot be changed in this event state"
        )
    if await feedback_questions_locked(db, event_id):
        raise HTTPException(
            409, "Feedback questions are locked because a volunteer has responded"
        )
    previous_questions = event.feedback_questions or []
    event.feedback_questions = [
        question.model_dump(mode="json") for question in data.questions
    ]
    if previous_questions != event.feedback_questions:
        await capture(
            db,
            actor_user_id=actor_id,
            action="EVENT_FEEDBACK_QUESTIONS_UPDATED",
            entity_type="event",
            entity_id=event.id,
            target={"name": event.title},
            changes={"question_count": len(data.questions)},
        )
    await db.commit()
    saved = await get_event(db, event_id)
    assert saved is not None
    return event_read(saved)


async def update_event_service_hours(
    db: AsyncSession,
    event_id: uuid.UUID,
    data: EventServiceHoursInput,
    actor_id: uuid.UUID,
) -> EventRead:
    event = await get_event(db, event_id, lock=True)
    if event is None:
        raise HTTPException(404, "Event not found")
    await _require_owner_or_admin(db, event, actor_id)
    if event.cancelled_at is not None or event.status in {"CANCELLED", "ARCHIVED"}:
        raise HTTPException(409, "Service hours cannot be changed for this event")
    if event.sessions:
        raise HTTPException(
            409, "Credited hours for this event are set in its daily schedule"
        )
    if event.start_at is None or event.end_at is None:
        raise HTTPException(409, "Set the event schedule before its service hours")
    scheduled_hours = Decimal(
        str((event.end_at - event.start_at).total_seconds())
    ) / Decimal(3600)
    if data.service_hours > scheduled_hours:
        raise HTTPException(
            422, "Credited service hours cannot exceed the scheduled event duration"
        )
    verified_count = await db.scalar(
        select(func.count(ServiceHourRecord.id)).where(
            ServiceHourRecord.event_id == event.id,
            ServiceHourRecord.status == "VERIFIED",
        )
    )
    if verified_count:
        raise HTTPException(
            409, "Event service hours cannot change after volunteer hours are verified"
        )
    previous_hours = event.service_hours
    event.service_hours = data.service_hours
    present_registrations = (
        await db.scalars(
            select(EventRegistration)
            .where(
                EventRegistration.event_id == event.id,
                EventRegistration.status == "REGISTERED",
                EventRegistration.attendance_status == "PRESENT",
                EventRegistration.attendance_review_resolved.is_(True),
            )
            .order_by(EventRegistration.volunteer_user_id)
            .with_for_update()
        )
    ).all()
    for registration in present_registrations:
        await verify_attendance_hours(db, event, registration, actor_id)
    if previous_hours != event.service_hours:
        await capture(
            db,
            actor_user_id=actor_id,
            action="EVENT_SERVICE_HOURS_UPDATED",
            entity_type="event",
            entity_id=event.id,
            changes={
                "before": {
                    "service_hours": format(previous_hours, ".2f")
                    if previous_hours is not None
                    else None
                },
                "after": {"service_hours": format(event.service_hours, ".2f")},
                "count": len(present_registrations),
            },
        )
    await db.commit()
    saved = await get_event(db, event.id)
    assert saved is not None
    return event_read(saved)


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
    if registration is None or _volunteer_attendance_review_required(
        event, registration, datetime.now(UTC)
    ):
        raise HTTPException(403, "Only volunteers marked present can submit feedback")
    feedback = await repo.get_event_feedback(db, event_id, user_id, lock=True)
    if feedback is not None:
        raise HTTPException(409, "Feedback has already been submitted and is read-only")
    question_rows = [
        EventFeedbackQuestion.model_validate(question)
        for question in (event.feedback_questions or [])
    ]
    allowed_answers = {str(question.id): question for question in question_rows}
    legacy_answers = {
        "00000000-0000-4000-8000-000000000001": data.overall_rating,
        "00000000-0000-4000-8000-000000000002": data.organization_rating,
        "00000000-0000-4000-8000-000000000003": data.relevance_rating,
        "00000000-0000-4000-8000-000000000004": data.safety_rating,
    }
    legacy_answers = {
        question_id: value
        for question_id, value in legacy_answers.items()
        if value is not None
    }
    answers = {**legacy_answers, **data.custom_answers}
    if set(answers) - set(allowed_answers):
        raise HTTPException(422, "Feedback contains an unknown custom question")
    normalized_answers: dict[str, object] = {}
    for question_id, question in allowed_answers.items():
        value = answers.get(question_id)
        if value is None or value == "" or value == []:
            if question.required:
                raise HTTPException(422, f"Answer “{question.prompt}” is required")
            continue
        if question.response_type == "RATING":
            valid = type(value) is int and 1 <= value <= question.rating_max
        elif question.response_type == "YES_NO":
            valid = type(value) is bool
        elif question.response_type == "SINGLE_CHOICE":
            valid = isinstance(value, str) and value in question.options
        elif question.response_type == "MULTIPLE_CHOICE":
            valid = (
                isinstance(value, list)
                and all(isinstance(item, str) for item in value)
                and len(value) == len(set(value))
                and all(item in question.options for item in value)
            )
        else:
            word_limit = (
                EVENT_FEEDBACK_SHORT_ANSWER_WORD_LIMIT
                if question.response_type == "SHORT_TEXT"
                else EVENT_FEEDBACK_PARAGRAPH_WORD_LIMIT
            )
            character_limit = (
                EVENT_FEEDBACK_SHORT_ANSWER_CHARACTER_LIMIT
                if question.response_type == "SHORT_TEXT"
                else EVENT_FEEDBACK_PARAGRAPH_CHARACTER_LIMIT
            )
            valid = (
                isinstance(value, str)
                and len(value.strip()) <= character_limit
                and len(value.split()) <= word_limit
            )
            if valid:
                value = value.strip()
        if not valid:
            raise HTTPException(422, f"Answer for “{question.prompt}” is invalid")
        normalized_answers[question_id] = value
    primary_rating = next(
        (question for question in question_rows if question.response_type == "RATING"),
        None,
    )
    primary_rating_value = (
        normalized_answers.get(str(primary_rating.id))
        if primary_rating is not None and primary_rating.rating_max <= 5
        else None
    )
    feedback = EventFeedback(
        event_id=event_id,
        volunteer_user_id=user_id,
        content=data.content,
        overall_rating=(
            primary_rating_value if type(primary_rating_value) is int else None
        ),
        organization_rating=_legacy_feedback_rating(
            question_rows, normalized_answers, 2
        ),
        relevance_rating=_legacy_feedback_rating(question_rows, normalized_answers, 3),
        safety_rating=_legacy_feedback_rating(question_rows, normalized_answers, 4),
        custom_answers=normalized_answers,
        submitted_at=datetime.now(UTC),
    )
    db.add(feedback)
    await capture(
        db,
        actor_user_id=user_id,
        action="EVENT_FEEDBACK_SUBMITTED",
        entity_type="event",
        entity_id=event.id,
        target={"name": event.title},
        changes={},
    )
    await db.commit()
    saved = await repo.get_event_feedback(db, event_id, user_id)
    assert saved is not None
    return event_feedback_read(saved)


def _report_changes(previous: dict, updated: dict) -> list[dict[str, str]]:
    # Only expose editable report values. Never include storage or user identifiers.
    fields = (
        "event_summary",
        "activity_partners",
        "activity_key_outcomes",
        "initiative_name",
        "initiative_objective",
        "initiative_outcome",
        "initiative_value_addition",
        "initiative_status",
        "initiative_ydf_alignment",
        "results_challenges",
        "challenges_risks",
        "opportunities",
        "funds_raised",
        "funds_received",
        "expenditure",
        "upcoming_plans",
        "testimonials",
        "media_links",
    )
    changes = []
    for field in fields:
        before = str(previous.get(field) or "")
        after = str(updated.get(field) or "")
        if before != after:
            changes.append({"field": field, "previous": before, "updated": after})

    def files(version: dict) -> dict[str, str]:
        return {
            item["id"]: item["original_filename"]
            for item in version.get("attachments", [])
        }

    old_files, new_files = files(previous), files(updated)
    if old_files != new_files:
        changes.append(
            {
                "field": "attachments",
                "previous": "\n".join(sorted(old_files.values())),
                "updated": "\n".join(sorted(new_files.values())),
            }
        )
    return changes


async def _report_with_activity(
    db: AsyncSession, report: EventReport, *, include_details: bool
) -> EventReportRead:
    from app.modules.events.schemas.event import EventReportActivity

    result = event_report_read(report)
    rows = (
        await db.execute(
            select(
                EventReportAction.action,
                EventReportAction.occurred_at,
                EventReportAction.actor_user_id,
            )
            .where(EventReportAction.report_id == report.id)
            .order_by(EventReportAction.occurred_at, EventReportAction.id)
        )
    ).all()
    entries = [(row.action, row.occurred_at, row.actor_user_id) for row in rows]
    recorded = {row.action for row in rows}
    # Draft edits are never part of a submitted version.
    versions: list[dict] = []
    if include_details and recorded.intersection({"resubmit", "return"}):
        versions = list(
            await db.scalar(
                select(EventReport.submission_history).where(
                    EventReport.id == report.id
                )
            )
            or []
        )
        if report.status != "DRAFT":
            versions.append(result.model_dump(mode="json"))

    if "submit" not in recorded and (
        report.status != "DRAFT" or report.returned_from_stage
    ):
        original = EventReport.submission_history[0]
        first_at, first_by = (
            await db.execute(
                select(
                    original["submitted_at"].astext,
                    original["submitted_by_user_id"].astext,
                ).where(EventReport.id == report.id)
            )
        ).one()
        if first_at and first_by:
            entries.append(
                ("submit", datetime.fromisoformat(first_at), uuid.UUID(first_by))
            )
        elif (
            not report.resubmitted_at
            and report.status != "DRAFT"
            and "resubmit" not in recorded
        ):
            entries.append(("submit", report.submitted_at, report.submitted_by_user_id))
    actor_ids = {actor for _, _, actor in entries if actor}
    if not entries:
        return result
    actors = {
        row.id: row
        for row in await db.execute(
            select(
                User.id,
                User.email,
                func.coalesce(
                    func.nullif(func.trim(UserProfile.full_name), ""),
                    func.nullif(
                        func.trim(
                            func.concat_ws(
                                " ", UserProfile.first_name, UserProfile.last_name
                            )
                        ),
                        "",
                    ),
                ).label("display_name"),
            )
            .outerjoin(UserProfile, UserProfile.user_id == User.id)
            .where(User.id.in_(actor_ids), User.deleted_at.is_(None))
        )
    }
    # Each submission has one snapshot. A return belongs to the preceding submission.
    # Avoid attributing details to the wrong revision if legacy history is incomplete.
    if len(versions) != sum(
        action in {"submit", "resubmit"} for action, _, _ in entries
    ):
        versions = []
    index = -1
    for action, at, actor in sorted(entries, key=lambda item: item[1]):
        if action in {"submit", "resubmit"}:
            index += 1
        reason = None
        changes = None
        if versions and index >= 0:
            if action == "return":
                reason = versions[index].get("review_comment")
            elif action == "resubmit" and index > 0:
                changes = _report_changes(versions[index - 1], versions[index])
        result.activity.append(
            EventReportActivity.model_validate(
                {
                    "action": action,
                    "occurred_at": at,
                    "actor_name": actors[actor].display_name
                    if actor in actors
                    else None,
                    "actor_email": actors[actor].email if actor in actors else None,
                    "reason": reason,
                    "changes": changes,
                }
            )
        )
    return result


async def read_event_report(
    db: AsyncSession, event_id: uuid.UUID, actor_id: uuid.UUID
) -> EventReportRead | None:
    event = await get_event(db, event_id)
    if event is None:
        raise HTTPException(404, "Event not found")
    is_admin, can_review = await event_visibility_context(db, actor_id)
    reviewer = await repo.can_review_report(db, actor_id, event_id)
    if not reviewer:
        await require_event_visible(
            db,
            event,
            actor_id,
            is_admin=is_admin,
            can_review=can_review,
            read_only=True,
        )
    report = await repo.get_event_report(db, event_id)
    if not report:
        return None
    include_details = (
        reviewer
        or is_admin
        or actor_id in {report.submitted_by_user_id, event.created_by_user_id}
        or bool(await repo.co_managed_event_ids(db, actor_id, [event.id]))
    )
    result = await _report_with_activity(db, report, include_details=include_details)
    result.can_return = reviewer and report.status == "SUBMITTED"
    return result


async def event_report_summary(
    db: AsyncSession, actor_id: uuid.UUID, search: str | None, scope: str
) -> EventReportSummary:
    from app.modules.permissions.repositories import get_user_permission_codes

    permissions = await get_user_permission_codes(db, actor_id)
    return EventReportSummary.model_validate(
        await repo.event_report_summary(db, actor_id, set(permissions), search, scope)
    )


async def list_event_reports(
    db: AsyncSession,
    pagination: PaginationParams,
    actor_id: uuid.UUID,
    search: str | None = None,
    event_status: str | None = None,
    report_status: str | None = None,
    scope: str = "all",
) -> tuple[list[EventReportListRead], PaginationMeta]:
    from app.modules.permissions.repositories import get_user_permission_codes

    permissions = await get_user_permission_codes(db, actor_id)
    reports, meta = await repo.list_event_reports(
        db,
        pagination,
        actor_id=actor_id,
        permissions=set(permissions),
        search=search,
        report_status=report_status,
        event_status=event_status,
        scope=scope,
    )
    submitter_ids = {
        row["submitted_by_user_id"]
        for row in reports
        if row["report_status"] not in {"DRAFT", "NOT_SUBMITTED"}
    }
    submitters: dict[uuid.UUID, str] = {}
    if submitter_ids:
        result = await db.execute(
            select(User.id, User.email, UserProfile.full_name)
            .outerjoin(UserProfile, UserProfile.user_id == User.id)
            .where(User.id.in_(submitter_ids))
        )
        submitters = {row.id: row.full_name or row.email for row in result}
    items = []
    for row in reports:
        values = dict(row)
        managed = values.pop("managed")
        reviewer = values.pop("reviewer")
        status = values["report_status"]
        submitted = status not in {"DRAFT", "NOT_SUBMITTED"}
        can_open = bool(
            managed or (submitted and ("events.manage_all" in permissions or reviewer))
        )
        if not submitted:
            values.update(
                submitted_at=None, submitted_by_user_id=None, review_comment=None
            )
        if not can_open:
            values.update(
                report_id=None, review_comment=None, submitted_by_user_id=None
            )
        items.append(
            EventReportListRead(
                **values,
                can_open=can_open,
                can_return=bool(reviewer and status == "SUBMITTED"),
                submitted_by_name=submitters.get(values["submitted_by_user_id"]),
            )
        )
    return items, meta


async def export_event_report(
    db: AsyncSession, event_id: uuid.UUID, actor_id: uuid.UUID
) -> tuple[str, bytes]:
    event = await get_event(db, event_id)
    if event is None:
        raise HTTPException(404, "Event not found")
    is_admin, can_review = await event_visibility_context(db, actor_id)
    reviewer = await repo.can_review_report(db, actor_id, event_id)
    if not reviewer:
        await require_event_visible(
            db,
            event,
            actor_id,
            is_admin=is_admin,
            can_review=can_review,
            read_only=True,
        )
    report = await repo.get_event_report(db, event_id)
    if report is None:
        raise HTTPException(404, "Event report not found")

    registered_total, *_ = await repo.participant_summary_counts(db, event_id)
    confirmed_present, gender_counts = await event_report_participant_counts(
        db, event_id
    )
    prepared_by = await db.scalar(
        select(UserProfile.full_name).where(
            UserProfile.user_id == report.submitted_by_user_id
        )
    )
    if not prepared_by:
        prepared_by = await db.scalar(
            select(User.email).where(User.id == report.submitted_by_user_id)
        )
    filename = re.sub(r"[^A-Za-z0-9._-]+", "-", event.title).strip("-._")
    filename = f"{filename or 'event'}-report.docx"
    return filename, build_event_report_docx(
        event,
        report,
        prepared_by=prepared_by or "Not recorded",
        registered_total=registered_total,
        participant_genders=gender_counts,
        confirmed_present=confirmed_present,
    )


async def _report_editor(
    db: AsyncSession, event_id: uuid.UUID, actor: WorkflowActor
) -> Event:
    actor_id = actor.user_id
    event = await get_event(db, event_id, lock=True)
    if event is None:
        raise HTTPException(404, "Event not found")
    co_manages = (
        bool(await repo.co_managed_event_ids(db, actor_id, [event.id]))
        if event.created_by_user_id != actor_id
        else False
    )
    if event.created_by_user_id != actor_id and not co_manages:
        raise HTTPException(404, "Event not found")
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

    if not co_manages:
        await _require_event_report_contributor_scope(
            db, event_id, actor_id, set(actor.roles)
        )
    return event


async def archive_submission(db: AsyncSession, report: EventReport) -> None:
    # Private snapshots never enter the audit log or the regular read response.
    await db.refresh(report, attribute_names=["submission_history"])
    snapshot = event_report_read(report).model_dump(mode="json")
    report.submission_history = [*report.submission_history, snapshot]


async def notify_report_reviewers(
    db: AsyncSession, report: EventReport, title: str, action: str
) -> None:
    from sqlalchemy import text

    from app.modules.coordinators.eligibility import (
        assignment_in_term,
        effective_role_code,
    )
    from app.modules.coordinators.models.area_assignment import (
        AdministrativeAreaCoordinatorAssignment as Assignment,
    )

    now = datetime.now(UTC)
    district = report.workflow_stage == "DZONGKHAG_REVIEW"

    def reviewers(role: str):
        return (
            select(distinct(User.id))
            .join(UserRole, UserRole.user_id == User.id)
            .join(Role, Role.id == UserRole.role_id)
            .join(RolePermission, RolePermission.role_id == Role.id)
            .join(Permission, Permission.id == RolePermission.permission_id)
            .where(
                User.status == UserStatus.ACTIVE,
                User.deleted_at.is_(None),
                Role.is_active.is_(True),
                Role.code == role,
                Permission.is_active.is_(True),
                Permission.code.in_(permission_groups_for("reports.read")),
                UserRole.expires_at.is_(None) | (UserRole.expires_at > now),
                # Nobody reviews their own report.
                User.id != report.submitted_by_user_id,
            )
        )

    role = "DZONGKHAG_COORDINATOR" if district else "ADMIN"
    query = reviewers(role)
    if district:
        query = query.join(Assignment, Assignment.user_id == User.id).where(
            assignment_in_term(Assignment, now),
            effective_role_code(Role.code, User.id, now, correlate=(User, Role))
            == role,
            Assignment.administrative_area_id.in_(
                text(
                    "SELECT dzongkhag_id FROM event_reporting_dzongkhags WHERE event_id = :event_id"
                ).bindparams(event_id=report.event_id)
            ),
        )
    recipients = list(await db.scalars(query))
    unassigned = district and not recipients
    if unassigned:
        # Only a coordinator can review at this stage, and an admin can assign one.
        recipients = list(await db.scalars(reviewers("ADMIN")))
    if not recipients:
        return
    heading, message = {
        "submit": (
            "Event report submitted",
            "The report is ready for review.",
        ),
        "withdraw": (
            "Event report withdrawn",
            "The coordinator withdrew the report for editing.",
        ),
        "resubmit": (
            "Event report resubmitted",
            "The revised report is ready for review.",
        ),
    }[action]
    if unassigned and action != "withdraw":
        message += (
            " No active Dzongkhag coordinator can review it. Assign one to continue."
        )
    await _notify_recipients(
        db,
        NotificationSend(
            type=f"EVENT_REPORT_{action.upper()}",
            category="EVENT",
            title=heading,
            body=f"{title}: {message}",
            channels=["IN_APP"],
            recipient_ids=[recipients[0]],
            action_path=f"/dashboard/events/{report.event_id}?tab=report",
            idempotency_key=f"event-report:{report.id}:{action}:{report.submitted_at.isoformat()}",
        ),
        recipients,
    )


async def revise_event_report(
    db: AsyncSession,
    event_id: uuid.UUID,
    data: EventReportRevisionInput,
    actor: WorkflowActor,
) -> EventReportRead:
    async with mutation(db):
        event = await _report_editor(db, event_id, actor)
        report = await repo.get_event_report(db, event_id, lock=True)
        if report is None:
            raise HTTPException(404, "Event report not found")
        if (
            data.submitted_at != report.submitted_at
            or _revision_action(report) != data.action
        ):
            raise HTTPException(
                409, "The report changed. Refresh and check its review status."
            )
        action = "withdraw"
        if report.submitted_at is not None:
            await mark_report_handled(db, report.id, report.submitted_at)
        await notify_report_reviewers(db, report, event.title, action)
        await archive_submission(db, report)
        report.change_requested_at = None
        report.returned_from_stage = report.workflow_stage
        report.status = "DRAFT"
        report.workflow_stage = "DRAFT"
        await emit(
            db,
            actor,
            "event_report",
            report.id,
            action,
            data={"status": report.status},
            recorder=capture,
        )
    return await _report_with_activity(db, report, include_details=True)


async def save_event_report(
    db: AsyncSession,
    event_id: uuid.UUID,
    data: EventReportInput,
    actor: WorkflowActor,
) -> EventReportRead:
    event = await _report_editor(db, event_id, actor)
    actor_id = actor.user_id
    roles = actor.roles
    report = await repo.get_event_report(db, event_id, lock=True)
    if report is not None and report.status in {"SUBMITTED", "APPROVED"}:
        raise HTTPException(
            409,
            "Approved reports are locked."
            if report.status == "APPROVED"
            else "Reopen the submitted report before editing.",
        )
    revision = bool(
        report and (report.status == "RETURNED" or report.returned_from_stage)
    )
    if report and report.status == "RETURNED":
        await archive_submission(db, report)
    now = datetime.now(UTC)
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
            activity_partners=data.activity_partners,
            activity_key_outcomes=data.activity_key_outcomes,
            initiative_name=data.initiative_name,
            initiative_objective=data.initiative_objective,
            initiative_outcome=data.initiative_outcome,
            initiative_value_addition=data.initiative_value_addition,
            initiative_status=data.initiative_status,
            initiative_ydf_alignment=data.initiative_ydf_alignment,
            challenges_risks=data.challenges_risks,
            opportunities=data.opportunities,
            upcoming_plans=data.upcoming_plans,
            testimonials=data.testimonials,
            media_links=data.media_links,
            funds_raised=data.funds_raised,
            funds_received=data.funds_received,
            expenditure=data.expenditure,
            submitted_at=now,
            status="DRAFT" if data.workflow_action == "SAVE_DRAFT" else "SUBMITTED",
            workflow_stage=(
                "DRAFT"
                if data.workflow_action == "SAVE_DRAFT"
                else "DZONGKHAG_REVIEW"
                if "CLUSTER_COORDINATOR" in roles and "ADMIN" not in roles
                else "ADMIN_REVIEW"
            ),
            attachments=[],
        )
        db.add(report)
        await db.flush()
    else:
        report.submitted_by_user_id = actor_id
        report.event_summary = data.event_summary
        report.results_challenges = data.results_challenges
        report.activity_partners = data.activity_partners
        report.activity_key_outcomes = data.activity_key_outcomes
        report.initiative_name = data.initiative_name
        report.initiative_objective = data.initiative_objective
        report.initiative_outcome = data.initiative_outcome
        report.initiative_value_addition = data.initiative_value_addition
        report.initiative_status = data.initiative_status
        report.initiative_ydf_alignment = data.initiative_ydf_alignment
        report.challenges_risks = data.challenges_risks
        report.opportunities = data.opportunities
        report.upcoming_plans = data.upcoming_plans
        report.testimonials = data.testimonials
        report.media_links = data.media_links
        report.funds_raised = data.funds_raised
        report.funds_received = data.funds_received
        report.expenditure = data.expenditure
        if data.workflow_action == "SUBMIT" or not revision:
            report.submitted_at = now
        if data.workflow_action == "SAVE_DRAFT":
            report.status = "DRAFT"
            report.workflow_stage = "DRAFT"
        else:
            report.status = "SUBMITTED"
            report.workflow_stage = report.returned_from_stage or (
                "DZONGKHAG_REVIEW"
                if "CLUSTER_COORDINATOR" in roles and "ADMIN" not in roles
                else "ADMIN_REVIEW"
            )
            report.returned_from_stage = None
            report.review_comment = None
            report.reviewed_by_user_id = None
            report.reviewed_at = None
        requested_file_ids = set(data.attachment_file_ids)
        report.attachments[:] = [
            link for link in report.attachments if link.file_id in requested_file_ids
        ]

    for file in files:
        if file.is_temporary:
            await capture_file(db, file, actor_id, "FILE_PROMOTED")
        file.is_temporary = False
        file.expires_at = None
        if file.id not in current_file_ids:
            report.attachments.append(
                EventReportFile(file_id=file.id, uploaded_by_user_id=actor_id)
            )

    report.last_edited_at = now
    action = "save_draft" if report.status == "DRAFT" else "submit"
    async with mutation(db):
        if revision and report.status == "SUBMITTED":
            action = "resubmit"
            report.resubmitted_at = now
        if action != "save_draft":
            await notify_report_reviewers(db, report, event.title, action)
            db.add(
                EventReportAction(
                    report_id=report.id,
                    action=action,
                    actor_user_id=actor_id,
                    occurred_at=now,
                )
            )
        await emit(
            db,
            actor,
            "event_report",
            report.id,
            action,
            occurred_at=now,
            data={"status": report.status},
            audit_changes={"count": len(data.attachment_file_ids)},
            recorder=capture,
        )
    saved = await repo.get_event_report(db, event_id)
    assert saved is not None
    return await _report_with_activity(db, saved, include_details=True)


async def delete_event_report_draft(
    db: AsyncSession, event_id: uuid.UUID, actor: WorkflowActor
) -> None:
    event = await get_event(db, event_id, lock=True)
    if event is None:
        raise HTTPException(404, "Event report not found")
    if event.created_by_user_id == actor.user_id:
        await _require_event_report_contributor_scope(
            db, event_id, actor.user_id, set(actor.roles)
        )
    elif not await repo.co_managed_event_ids(db, actor.user_id, [event.id]):
        raise HTTPException(404, "Event report not found")
    report = await repo.get_event_report(db, event_id)
    if report is None:
        raise HTTPException(404, "Event report not found")
    if report.submitted_by_user_id != actor.user_id:
        raise HTTPException(404, "Event report not found")
    if report.status != "DRAFT" or report.returned_from_stage:
        raise HTTPException(
            409, "Only a draft that has never been submitted can be deleted"
        )
    async with mutation(db):
        await emit(
            db,
            actor,
            "event_report",
            report.id,
            "delete_draft",
            data={"before": {"status": report.status}, "after": None},
            recorder=capture,
        )
        await db.delete(report)


async def _require_event_report_contributor_scope(
    db: AsyncSession,
    event_id: uuid.UUID,
    actor_id: uuid.UUID,
    roles: set[str],
) -> None:
    if "ADMIN" in roles:
        return
    assigned = await db.scalar(
        select(
            exists().where(
                EventOrganization.event_id == event_id,
                EventOrganization.organization_id.in_(organization_scope(actor_id)),
            )
            | exists().where(
                EventDzongkhag.event_id == event_id,
                EventDzongkhag.dzongkhag_id.in_(area_scope(actor_id)),
            )
        )
    )
    if not assigned:
        raise HTTPException(404, "Event report not found")


async def get_submission_policy(
    db: AsyncSession, actor_id: uuid.UUID
) -> EventSubmissionPolicy:
    from app.modules.permissions.repositories import get_user_permission_codes

    permissions = await get_user_permission_codes(db, actor_id)
    if "events.manage_all" in permissions:
        return EventSubmissionPolicy(submission_mode="DIRECT_PUBLISH")
    areas = (
        (
            await db.execute(
                select(Location.id, Location.name)
                .join(LocationType, LocationType.id == Location.location_type_id)
                .join(Country, Country.id == Location.country_id)
                .where(
                    Location.id.in_(area_scope(actor_id)),
                    Location.is_active.is_(True),
                    LocationType.code == "DZONGKHAG",
                    Country.is_bhutan.is_(True),
                )
                .order_by(Location.name, Location.id)
            )
        )
        .mappings()
        .all()
    )
    organizations = (
        (
            await db.execute(
                select(Organization.id, Organization.name)
                .join(
                    OrganizationType,
                    OrganizationType.id == Organization.organization_type_id,
                )
                .where(
                    Organization.status == "ACTIVE",
                    OrganizationType.is_active.is_(True),
                    Organization.id.in_(organization_scope(actor_id))
                    | Organization.location_id.in_(area_descendants(actor_id)),
                )
                .order_by(Organization.name, Organization.id)
            )
        )
        .mappings()
        .all()
    )
    if not areas and not organizations:
        raise HTTPException(403, "An active coordinator assignment is required")
    return EventSubmissionPolicy(
        submission_mode="APPROVAL_REQUIRED" if areas else "DIRECT_PUBLISH",
        organizations=[EventCatalogItem.model_validate(row) for row in organizations],
        dzongkhags=[EventCatalogItem.model_validate(row) for row in areas],
        restricted=True,
    )


def _assigned_event_audience(
    policy: EventSubmissionPolicy,
    organization_ids: list[uuid.UUID],
    dzongkhag_ids: list[uuid.UUID],
) -> tuple[list[uuid.UUID], list[uuid.UUID]]:
    organizations = [row.id for row in policy.organizations]
    dzongkhags = [row.id for row in policy.dzongkhags]
    selected_organizations = [
        item for item in organizations if item in organization_ids
    ]
    selected_dzongkhags = [item for item in dzongkhags if item in dzongkhag_ids]
    if selected_organizations or selected_dzongkhags:
        return selected_organizations, selected_dzongkhags
    if len(organizations) == 1 and not dzongkhags:
        return organizations, dzongkhags
    if len(dzongkhags) == 1:
        return [], dzongkhags
    return [], []


def _apply_audience_policy(
    data: EventDraftInput, policy: EventSubmissionPolicy
) -> EventDraftInput:
    if not policy.restricted:
        return data
    if policy.dzongkhags:
        if data.visibility_scope == "ALL_VOLUNTEERS":
            organizations, dzongkhags = [], [row.id for row in policy.dzongkhags]
        else:
            allowed_organizations = {row.id for row in policy.organizations}
            organizations = [
                item for item in data.organization_ids if item in allowed_organizations
            ]
            # "All volunteers" is stored as the coordinator's own Dzongkhags, so
            # saving the event again or approving its changes must accept that.
            allowed_dzongkhags = {row.id for row in policy.dzongkhags}
            dzongkhags = (
                []
                if data.organization_ids
                else [item for item in data.dzongkhag_ids if item in allowed_dzongkhags]
            )
    else:
        organizations, dzongkhags = _assigned_event_audience(
            policy, data.organization_ids, data.dzongkhag_ids
        )
    if not organizations and not dzongkhags:
        raise HTTPException(422, "Select at least one assigned event audience")
    return data.model_copy(
        update={
            "visibility_scope": "RESTRICTED",
            "organization_ids": organizations,
            "dzongkhag_ids": dzongkhags,
            "audience_user_ids": [],
        }
    )


def _set_publication_scope(event: Event, policy: EventSubmissionPolicy) -> None:
    if policy.restricted:
        organizations, dzongkhags = _assigned_event_audience(
            policy,
            [link.organization_id for link in event.organization_links],
            [link.dzongkhag_id for link in event.dzongkhag_links],
        )
        event.visibility_scope = "RESTRICTED"
        event.organization_links = [
            EventOrganization(organization_id=item) for item in organizations
        ]
        event.dzongkhag_links = [
            EventDzongkhag(dzongkhag_id=item) for item in dzongkhags
        ]
        event.audience_user_links = []


def _event_status(event: Event, registered_count: int) -> str:
    if event.status == "OPEN":
        if event.end_at and event.end_at <= datetime.now(UTC):
            return "COMPLETED"
        if event.capacity is not None and registered_count >= event.capacity:
            return "FULL"
    return event.status


def event_read(
    event: Event,
    *,
    registered_count: int = 0,
    withdrawn_count: int = 0,
    participated_count: int = 0,
    absent_count: int = 0,
    attendance_review_count: int = 0,
    creator_credit_eligible: bool | None = None,
    gender_counts: dict[str, int] | None = None,
    present_gender_counts: dict[str, int] | None = None,
    feedback_questions_locked: bool = False,
    has_protected_history: bool | None = None,
    can_co_manage: bool = False,
) -> EventRead:
    gender_counts = gender_counts or {}
    present_gender_counts = present_gender_counts or {}
    status = _event_status(event, registered_count)
    publication_approvals = [
        request
        for request in event.approval_requests
        if request.request_type == "PUBLICATION"
    ]
    approval = (
        sorted(publication_approvals, key=lambda row: row.submitted_at)[-1:]
        if publication_approvals
        else []
    )

    return EventRead.model_validate(
        {
            "id": event.id,
            "has_protected_history": has_protected_history,
            "can_co_manage": can_co_manage,
            "title": event.title,
            "description": _rich_text(event.description),
            "event_type_id": event.event_type_id,
            "event_type_name": event.event_type.name,
            "created_by_user_id": event.created_by_user_id,
            "start_at": event.start_at,
            "end_at": event.end_at,
            "service_hours": event.service_hours,
            "sessions": [
                {
                    "id": session.id,
                    "session_order": session.session_order,
                    "session_date": session.session_date,
                    "start_at": session.start_at,
                    "end_at": session.end_at,
                    "service_hours": session.service_hours,
                }
                for session in event.sessions
            ],
            "registration_closes_at": event.registration_closes_at,
            "participation_format": event.participation_format,
            "venue_name": _rich_text(event.venue_name or event.address),
            "meeting_platform": event.meeting_platform,
            "meeting_platform_name": event.meeting_platform_name,
            "meeting_link": event.meeting_link,
            "capacity": event.capacity,
            "registered_count": registered_count,
            "withdrawn_count": withdrawn_count,
            "participated_count": participated_count,
            "absent_count": absent_count,
            "attendance_review_count": attendance_review_count,
            "creator_credit_eligible": creator_credit_eligible,
            "female_count": gender_counts.get("FEMALE", 0),
            "male_count": gender_counts.get("MALE", 0),
            "other_count": gender_counts.get("OTHER", 0),
            "unspecified_gender_count": gender_counts.get("UNSPECIFIED", 0),
            "present_female_count": present_gender_counts.get("FEMALE", 0),
            "present_male_count": present_gender_counts.get("MALE", 0),
            "present_other_count": present_gender_counts.get("OTHER", 0),
            "present_unspecified_gender_count": present_gender_counts.get(
                "UNSPECIFIED", 0
            ),
            "min_age": event.min_age,
            "max_age": event.max_age,
            "allowed_gender": event.allowed_gender,
            "allowance_provided": event.allowance_provided,
            "allowance_amount": event.allowance_amount,
            "allowance_payment_basis": event.allowance_payment_basis,
            "visibility_scope": event.visibility_scope,
            "audience_users": [
                {"id": link.user_id, "name": link.user.username}
                for link in event.audience_user_links
            ],
            "audience_organizations": [
                {
                    "id": link.organization.id,
                    "name": link.organization.name,
                    "logo_file_id": link.organization.logo_file_id,
                }
                for link in event.organization_links
            ],
            "audience_dzongkhags": [
                {"id": link.dzongkhag.id, "name": link.dzongkhag.name}
                for link in event.dzongkhag_links
            ],
            "status": status,
            "approval_status": event.approval_status,
            "approval_comment": approval[0].comment if approval else None,
            "change_request_pending": any(
                request.request_type == "CHANGE" and request.status == "PENDING"
                for request in event.approval_requests
            ),
            "registration_scheduled_closes_at": (
                event.registration_scheduled_closes_at
            ),
            "published_at": event.published_at,
            "completed_at": event.completed_at,
            "cancelled_at": event.cancelled_at,
            "cancellation_reason": event.cancellation_reason,
            "archived_at": event.archived_at,
            "created_at": event.created_at,
            "updated_at": event.updated_at,
            "required_skills": [
                {"id": link.skill.id, "name": link.skill.name}
                for link in event.skill_links
            ],
            "focus_areas": [
                {"id": link.focus_area.id, "name": link.focus_area.name}
                for link in event.focus_area_links
            ],
            "sdgs": [
                {"id": link.sdg.id, "name": link.sdg.name} for link in event.sdg_links
            ],
            "gnh_pillars": [
                {"id": link.gnh_pillar.id, "name": link.gnh_pillar.name}
                for link in event.gnh_pillar_links
            ],
            "attachments": [
                {
                    "id": link.file.id,
                    "original_filename": link.file.original_filename,
                    "mime_type": link.file.detected_mime_type or link.file.mime_type,
                    "size_bytes": link.file.size_bytes,
                }
                for link in event.file_links
                if link.file.deleted_at is None
            ],
            "banner_image": _event_banner_read(event),
            "banner_theme": event.banner_theme,
            "timezone_name": event.timezone_name,
            "feedback_questions": [
                EventFeedbackQuestion.model_validate(question)
                for question in (event.feedback_questions or [])
            ],
            "feedback_questions_locked": feedback_questions_locked,
        }
    )


def _event_banner_read(event: Event) -> EventFileRead | None:
    file = getattr(event, "banner_image_file", None)
    if file is None or file.deleted_at is not None:
        return None
    return EventFileRead(
        id=file.id,
        original_filename=file.original_filename,
        mime_type=file.detected_mime_type or file.mime_type,
        size_bytes=file.size_bytes,
    )


async def event_visibility_context(
    db: AsyncSession, actor_id: uuid.UUID
) -> tuple[bool, bool]:
    from app.modules.permissions.repositories import get_user_permission_codes

    permissions = await get_user_permission_codes(db, actor_id)
    is_admin = "events.manage_all" in permissions
    return is_admin, "events.approve" in permissions


async def require_event_visible(
    db: AsyncSession,
    event: Event,
    actor_id: uuid.UUID,
    *,
    is_admin: bool,
    can_review: bool,
    read_only: bool = False,
) -> None:
    pending_change_request = any(
        request.request_type == "CHANGE" and request.status == "PENDING"
        for request in event.approval_requests
    )
    reviewer_visible = can_review and (
        event.status == "PENDING_APPROVAL" or pending_change_request
    )
    # Seeing every event does not extend to other people's drafts.
    if not (
        (is_admin and event.status != "DRAFT")
        or event.created_by_user_id == actor_id
        or reviewer_visible
        or await repo.co_managed_event_ids(
            db, actor_id, [event.id], read_only=read_only
        )
    ):
        raise HTTPException(404, "Event not found")


async def _require_owner_or_admin(
    db: AsyncSession, event: Event, actor_id: uuid.UUID
) -> None:
    if event.created_by_user_id == actor_id:
        return
    from app.modules.permissions.repositories import get_user_permission_codes

    # Drafts stay private to their creator and co-managers, even for admins.
    if event.status == "DRAFT" or "events.manage_all" not in (
        await get_user_permission_codes(db, actor_id)
    ):
        raise HTTPException(404, "Event not found")


async def require_event_management_access(
    db: AsyncSession, event: Event, actor_id: uuid.UUID
) -> None:
    if event.created_by_user_id != actor_id and await repo.co_managed_event_ids(
        db, actor_id, [event.id]
    ):
        return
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
    db: AsyncSession,
    event: Event,
    data: EventDraftInput,
    actor_id: uuid.UUID,
    *,
    file_owner_id: uuid.UUID | None = None,
) -> None:
    uploader_id = file_owner_id or actor_id
    # A new or changed deadline must be ahead of now; an unchanged past
    # deadline may stay, so other details of an older event can still be edited.
    if (
        data.registration_closes_at is not None
        and data.registration_closes_at != event.registration_closes_at
        and data.registration_closes_at <= datetime.now(UTC)
    ):
        raise HTTPException(422, "Registration deadline must be later than now")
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
                        Country.is_bhutan.is_(True),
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
            "banner_file_id",
            "organization_ids",
            "dzongkhag_ids",
            "audience_user_ids",
            "feedback_questions",
            "sessions",
            "single_overnight_session",
        }
    )
    if values.get("registration_closes_at") != event.registration_closes_at:
        # A new deadline replaces one held back by closing registration early.
        event.registration_scheduled_closes_at = None
    for name, value in values.items():
        setattr(event, name, value)
    event.feedback_questions = [
        question.model_dump(mode="json") for question in data.feedback_questions
    ]
    session_timezone = ZoneInfo(data.timezone_name)
    proposed_sessions = [
        (
            session.start_at.astimezone(session_timezone).date(),
            session.start_at,
            session.end_at,
            session.service_hours,
        )
        for session in data.sessions
    ]
    existing_sessions = {session.session_date: session for session in event.sessions}
    existing_schedule = [
        (
            session.session_date,
            session.start_at,
            session.end_at,
            session.service_hours,
        )
        for session in event.sessions
    ]
    if existing_schedule != proposed_sessions and existing_sessions:
        session_ids = [session.id for session in event.sessions]
        has_attendance_evidence = await db.scalar(
            select(
                or_(
                    exists().where(
                        EventSessionAttendance.event_session_id.in_(session_ids)
                    ),
                    exists().where(EventSessionFile.event_session_id.in_(session_ids)),
                )
            )
        )
        if has_attendance_evidence:
            raise HTTPException(
                409,
                "Daily sessions cannot be changed after attendance or evidence is recorded",
            )
    updated_sessions = []
    for index, (session_date, start_at, end_at, service_hours) in enumerate(
        proposed_sessions
    ):
        session = existing_sessions.get(session_date) or EventSession(
            session_date=session_date
        )
        session.session_order = index
        session.session_date = session_date
        session.start_at = start_at
        session.end_at = end_at
        session.service_hours = service_hours
        updated_sessions.append(session)
    event.sessions = updated_sessions

    if data.banner_file_id != event.banner_file_id:
        old_banner = event.banner_image_file
        new_banner = None
        if data.banner_file_id is not None:
            new_banner = await db.scalar(
                select(File).where(File.id == data.banner_file_id).with_for_update()
            )
            if (
                new_banner is None
                or new_banner.uploaded_by_user_id != uploader_id
                or new_banner.purpose != GENERAL_PRIVATE_IMAGE
                or new_banner.status != FileStatus.READY
                or new_banner.deleted_at is not None
                or new_banner.detected_mime_type not in {"image/jpeg", "image/png"}
                or not new_banner.size_bytes
                or new_banner.size_bytes > MAX_EVENT_REPORT_IMAGE_SIZE
            ):
                raise HTTPException(
                    422,
                    "The event banner must be your verified PNG or JPEG image of 5 MB or less",
                )
            if new_banner.is_temporary:
                await capture_file(db, new_banner, actor_id, "FILE_PROMOTED")
            new_banner.is_temporary = False
            new_banner.expires_at = None
        if old_banner is not None:
            await capture_file(db, old_banner, actor_id, "FILE_SOFT_DELETED")
            old_banner.status = FileStatus.DELETED
            old_banner.deleted_at = datetime.now(UTC)
        event.banner_image_file = new_banner
        event.banner_file_id = data.banner_file_id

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

    user_ids = (
        set(data.audience_user_ids) if data.visibility_scope == "RESTRICTED" else set()
    )
    if user_ids:
        active_users = set(
            await db.scalars(
                select(User.id).where(
                    User.id.in_(user_ids),
                    User.status == UserStatus.ACTIVE,
                    User.deleted_at.is_(None),
                )
            )
        )
        if active_users != user_ids:
            raise HTTPException(422, "One or more selected users are unavailable")
    event.audience_user_links = [
        EventAudienceUser(user_id=user_id) for user_id in user_ids
    ]

    current_links = {link.file_id: link for link in event.file_links}
    requested = set(data.attachment_file_ids)
    new_ids = requested - current_links.keys()
    if len(requested) > 1 and new_ids:
        raise HTTPException(422, "An event can have only one supporting PDF.")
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
                file.uploaded_by_user_id != uploader_id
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
            if file.is_temporary:
                await capture_file(db, file, actor_id, "FILE_PROMOTED")
            file.is_temporary = False
            file.expires_at = None
            event.file_links.append(
                EventFile(file_id=file.id, uploaded_by_user_id=uploader_id)
            )
    removed = set(current_links) - requested
    if removed:
        for file_id in removed:
            file = current_links[file_id].file
            await capture_file(db, file, actor_id, "FILE_SOFT_DELETED")
            file.status = FileStatus.DELETED
            file.deleted_at = datetime.now(UTC)
        event.file_links = [
            link for link in event.file_links if link.file_id not in removed
        ]


async def create_draft(
    db: AsyncSession,
    data: EventDraftInput,
    actor_id: uuid.UUID,
    *,
    draft_id: uuid.UUID | None = None,
) -> EventRead:
    if draft_id is not None:
        # A lost create response can be retried with the same ID. Serialize the
        # initial lookup as there is no event row to lock before creation.
        await db.execute(
            select(
                func.pg_advisory_xact_lock(func.hashtextextended(str(draft_id), 122))
            )
        )
        existing = await get_event(db, draft_id)
        if existing is not None:
            if existing.created_by_user_id != actor_id:
                raise HTTPException(409, "This draft ID is already in use")
            return event_read(existing)
    data = _apply_audience_policy(data, await get_submission_policy(db, actor_id))
    event = Event(
        id=draft_id or uuid.uuid4(),
        title=data.title,
        event_type_id=data.event_type_id,
        created_by_user_id=actor_id,
        skill_links=[],
        focus_area_links=[],
        sdg_links=[],
        gnh_pillar_links=[],
        organization_links=[],
        dzongkhag_links=[],
        audience_user_links=[],
        file_links=[],
        sessions=[],
    )
    db.add(event)
    try:
        await db.flush()
        await _apply_input(db, event, data, actor_id)
        await capture(
            db,
            actor_user_id=actor_id,
            action="EVENT_CREATED",
            entity_type="event",
            entity_id=event.id,
            target={"name": event.title},
            changes={"status": event.status, "session_count": len(event.sessions)},
        )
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


def _event_change_current_values(event: Event) -> dict:
    return {
        "title": event.title,
        "event_type_id": event.event_type_id,
        "start_at": event.start_at,
        "end_at": event.end_at,
        "sessions": [
            {
                "start_at": session.start_at,
                "end_at": session.end_at,
                "service_hours": session.service_hours,
            }
            for session in event.sessions
        ],
        "registration_closes_at": event.registration_closes_at,
        "timezone_name": event.timezone_name,
        "participation_format": event.participation_format,
        "venue_name": event.venue_name or event.address,
        "meeting_platform": event.meeting_platform,
        "meeting_platform_name": event.meeting_platform_name,
        "meeting_link": event.meeting_link,
        "capacity": event.capacity,
        "min_age": event.min_age,
        "max_age": event.max_age,
        "allowed_gender": event.allowed_gender,
        "allowance_provided": event.allowance_provided,
        "allowance_amount": event.allowance_amount,
        "allowance_payment_basis": event.allowance_payment_basis,
        "visibility_scope": event.visibility_scope,
        "audience_user_ids": [link.user_id for link in event.audience_user_links],
        "organization_ids": [link.organization_id for link in event.organization_links],
        "dzongkhag_ids": [link.dzongkhag_id for link in event.dzongkhag_links],
        "feedback_questions": event.feedback_questions or [],
        "service_hours": event.service_hours,
    }


def _audit_event_values(event: Event) -> dict:
    values = _event_change_current_values(event)
    values.update(
        description=event.description,
        banner_file_id=event.banner_file_id,
        banner_theme=event.banner_theme,
        skill_ids={link.skill_id for link in event.skill_links},
        sdg_ids={link.sdg_id for link in event.sdg_links},
        focus_area_ids={link.focus_area_id for link in event.focus_area_links},
        gnh_pillar_ids={link.gnh_pillar_id for link in event.gnh_pillar_links},
        attachment_file_ids={link.file_id for link in event.file_links},
    )
    for field in ("audience_user_ids", "organization_ids", "dzongkhag_ids"):
        values[field] = set(values[field])
    return values


async def _audit_event_edit(
    db: AsyncSession, event: Event, actor_id: uuid.UUID, before: dict
) -> None:
    after = _audit_event_values(event)
    fields = sorted(key for key in before if before[key] != after[key])
    if not fields:
        return

    def schedule(values: dict) -> dict:
        return {
            **{
                key: values[key].isoformat() if values[key] else None
                for key in ("start_at", "end_at", "registration_closes_at")
                if key in fields
            },
            "session_count": len(values["sessions"]),
        }

    await capture(
        db,
        actor_user_id=actor_id,
        action="EVENT_UPDATED",
        entity_type="event",
        entity_id=event.id,
        target={"name": event.title},
        changes={
            "changed_fields": fields,
            "before": schedule(before),
            "after": schedule(after),
        },
    )


def _same_event_field(field: str, current, proposed) -> bool:
    if field in {"organization_ids", "dzongkhag_ids", "audience_user_ids"}:
        return {str(value) for value in current} == {str(value) for value in proposed}
    if field == "feedback_questions":
        proposed_values = [item.model_dump(mode="json") for item in proposed]
        return proposed_values == current
    if field == "sessions":
        proposed_values = [
            {
                "start_at": item.start_at,
                "end_at": item.end_at,
                "service_hours": item.service_hours,
            }
            for item in proposed
        ]
        return proposed_values == current
    if field == "venue_name":
        return sanitize_html(current or "") == sanitize_html(proposed or "")
    return current == proposed


def _changed_approval_fields(event: Event, data: EventDraftInput) -> list[str]:
    current_values = _event_change_current_values(event)
    changed = [
        field
        for field in APPROVAL_REQUIRED_EVENT_FIELDS
        if not _same_event_field(field, current_values[field], getattr(data, field))
    ]
    schedule_changed = any(
        field in changed
        for field in ("start_at", "end_at", "timezone_name", "sessions")
    )
    if schedule_changed and data.service_hours != event.service_hours:
        changed.append("service_hours")
    return changed


async def _event_approval_recipients(db: AsyncSession) -> list[uuid.UUID]:
    now = datetime.now(UTC)
    return list(
        await db.scalars(
            select(distinct(User.id))
            .join(UserRole, UserRole.user_id == User.id)
            .join(Role, Role.id == UserRole.role_id)
            .join(RolePermission, RolePermission.role_id == Role.id)
            .join(Permission, Permission.id == RolePermission.permission_id)
            .where(
                User.status == UserStatus.ACTIVE,
                User.deleted_at.is_(None),
                Role.is_active.is_(True),
                Permission.is_active.is_(True),
                Permission.code.in_(permission_groups_for("events.approve")),
                (UserRole.expires_at.is_(None)) | (UserRole.expires_at > now),
            )
        )
    )


async def _notify_volunteers_of_edit(
    db: AsyncSession, event: Event, actor_id: uuid.UUID, before: dict
) -> None:
    """Tell registered volunteers what an edit or approved change altered."""
    after = _audit_event_values(event)

    def differs(field: str) -> bool:
        if field in {"description", "venue_name"}:
            return sanitize_html(before[field] or "") != sanitize_html(
                after[field] or ""
            )
        return before[field] != after[field]

    changed = list(
        dict.fromkeys(
            label for field, label in VOLUNTEER_CHANGE_LABELS.items() if differs(field)
        )
    )
    renamed = before["title"] != after["title"]
    if not changed and not renamed:
        return
    recipient_ids = list(
        await db.scalars(
            select(EventRegistration.volunteer_user_id).where(
                EventRegistration.event_id == event.id,
                EventRegistration.status == "REGISTERED",
                EventRegistration.volunteer_user_id != actor_id,
            )
        )
    )
    if not recipient_ids:
        return
    body = (
        f'"{before["title"]}" is now called "{event.title}".'
        if renamed
        else f'The details of "{event.title}" were updated.'
    )
    if changed:
        body += f" Changed: {', '.join(changed)}."
    email_body = body
    body += " Review the updated event details."
    # Text and document edits are frequent and rarely alter plans, so they stay
    # in-app instead of using one email per volunteer.
    email = renamed or bool(set(changed) - {"description", "attached document"})
    notice = NotificationSend(
        type="EVENT_DETAILS_UPDATED",
        category="EVENT",
        title="Event details updated",
        body=body,
        recipient_ids=[recipient_ids[0]],
        channels=["IN_APP", "EMAIL"] if email else ["IN_APP"],
        action_path=f"/dashboard/volunteer-events/{event.id}",
        email_subject=subject_line(f"Event details updated: {event.title}"),
        email_body=email_body,
        idempotency_key=f"event-edited:{event.id}:{uuid.uuid4()}",
    )
    if not email or PLAN_CHANGES & set(changed):
        await _notify_recipients(db, notice, recipient_ids, urgent=True)
        return
    # Other edits often come in quick succession, so they share one email.
    for start in range(0, len(recipient_ids), 500):
        chunk = recipient_ids[start : start + 500]
        sent = await NotificationService(db).send(
            notice.model_copy(update={"recipient_ids": chunk}), queue_email=False
        )
        await queue_event_update_emails(
            db,
            event.id,
            sent["message_id"],
            chunk,
            get_settings().notice_email_delay_seconds,
        )


async def _notify_recipients(
    db: AsyncSession,
    data: NotificationSend,
    recipient_ids: list[uuid.UUID],
    *,
    urgent: bool = False,
) -> None:
    if not recipient_ids:
        return

    async def recipients():
        for recipient_id in recipient_ids:
            yield recipient_id

    notification = data.model_copy(update={"recipient_ids": [recipient_ids[0]]})
    async for _ in NotificationService(db).send_many(
        notification, recipients(), urgent=urgent
    ):
        pass


async def preview_event_schedule(
    db: AsyncSession, data: EventScheduleCheck, actor_id: uuid.UUID
) -> None:
    if data.event_id is None:
        conflict = await schedule_conflict(
            db, None, data, actor_id, personal=True, preview=True
        )
        if conflict:
            raise HTTPException(409, conflict)
        return
    event = await get_event(db, data.event_id)
    if event is None:
        raise HTTPException(404, "Event not found")
    await require_event_management_access(db, event, actor_id)
    if (
        event.status == "OPEN"
        and (event.start_at, event.end_at) == (data.start_at, data.end_at)
        and [(s.start_at, s.end_at) for s in event.sessions]
        == [(s.start_at, s.end_at) for s in data.sessions]
    ):
        # An unrelated edit must not reapply a newly increased scheduling gap.
        return
    await check_coordinators(db, event, actor_id, data, preview=True)


async def _validate_published_edit(
    db: AsyncSession,
    event: Event,
    data: EventDraftInput,
    now: datetime,
    actor_id: uuid.UUID,
) -> None:
    if data.start_at is None or data.start_at <= now:
        raise HTTPException(409, "Set a future start time for the published event")
    registered_count = await db.scalar(
        select(func.count(EventRegistration.id)).where(
            EventRegistration.event_id == event.id,
            EventRegistration.status == "REGISTERED",
        )
    )
    if not registered_count:
        current = _event_change_current_values(event)
        if any(
            not _same_event_field(field, current[field], getattr(data, field))
            for field in ("start_at", "end_at", "sessions", "timezone_name")
        ):
            await check_coordinators(db, event, actor_id, data)
        return
    if data.capacity is not None and data.capacity < registered_count:
        raise HTTPException(
            409, f"Capacity must cover all {registered_count} registered volunteers"
        )
    locked_fields = (
        "start_at",
        "end_at",
        "sessions",
        "timezone_name",
        "participation_format",
        "venue_name",
        "meeting_platform",
        "meeting_platform_name",
        "meeting_link",
        "min_age",
        "max_age",
        "allowed_gender",
        "allowance_provided",
        "allowance_amount",
        "allowance_payment_basis",
        "visibility_scope",
        "audience_user_ids",
        "organization_ids",
        "dzongkhag_ids",
        "service_hours",
    )
    current = _event_change_current_values(event)
    locked_changes = [
        EVENT_CHANGE_FIELD_LABELS[field]
        for field in locked_fields
        if not _same_event_field(field, current[field], getattr(data, field))
    ]
    if locked_changes:
        raise HTTPException(
            409,
            "These fields are locked because volunteers are registered: "
            + ", ".join(locked_changes),
        )


async def update_draft(
    db: AsyncSession, event_id: uuid.UUID, data: EventDraftInput, actor_id: uuid.UUID
) -> EventRead:
    event = await get_event(db, event_id, lock=True)
    if event is None:
        raise HTTPException(404, "Event not found")
    if event.status == "REJECTED" and event.created_by_user_id != actor_id:
        raise HTTPException(404, "Event not found")
    await require_event_management_access(db, event, actor_id)
    before_edit = _audit_event_values(event)
    can_co_manage = actor_id != event.created_by_user_id and bool(
        await repo.co_managed_event_ids(db, actor_id, [event.id])
    )
    if can_co_manage:
        # Delegated managers can edit details within the existing audience.
        current = _event_change_current_values(event)
        data = data.model_copy(
            update={
                field: current[field]
                for field in (
                    "visibility_scope",
                    "audience_user_ids",
                    "organization_ids",
                    "dzongkhag_ids",
                )
            }
        )
    else:
        data = _apply_audience_policy(data, await get_submission_policy(db, actor_id))
    if event.status == "OPEN":
        now = datetime.now(UTC)
        if event.start_at is None or event.start_at <= now:
            raise HTTPException(
                409, "Published events can only be edited before they start"
            )
        pending_change = next(
            (
                request
                for request in event.approval_requests
                if request.request_type == "CHANGE" and request.status == "PENDING"
            ),
            None,
        )
        if pending_change is not None:
            raise HTTPException(
                409, "Resolve the pending event change request before editing again"
            )
        await _validate_published_edit(db, event, data, now, actor_id)
        protected_changes = (
            _changed_approval_fields(event, data)
            if event.approval_status == "APPROVED"
            else []
        )
        if not _same_event_field(
            "feedback_questions",
            event.feedback_questions or [],
            data.feedback_questions,
        ):
            feedback_count = await db.scalar(
                select(func.count(EventFeedback.id)).where(
                    EventFeedback.event_id == event.id
                )
            )
            if feedback_count:
                raise HTTPException(
                    409,
                    "Feedback questions are locked because a volunteer has responded",
                )
        service_hours_changed = data.service_hours != event.service_hours
        service_hours_requires_approval = service_hours_changed and any(
            field in protected_changes
            for field in ("start_at", "end_at", "timezone_name", "sessions")
        )
        if service_hours_requires_approval:
            protected_changes.append("service_hours")
        if service_hours_changed:
            verified_count = await db.scalar(
                select(func.count(ServiceHourRecord.id)).where(
                    ServiceHourRecord.event_id == event.id,
                    ServiceHourRecord.status == "VERIFIED",
                )
            )
            if verified_count:
                raise HTTPException(
                    409,
                    "Credited service hours cannot change after volunteer hours are verified",
                )
        try:
            if protected_changes:
                current_values = _event_change_current_values(event)
                safe_data = data.model_copy(
                    update={
                        **{
                            field: current_values[field]
                            for field in APPROVAL_REQUIRED_EVENT_FIELDS
                        },
                        "sessions": [
                            EventSessionInput.model_validate(session)
                            for session in current_values["sessions"]
                        ],
                        "feedback_questions": [
                            EventFeedbackQuestion.model_validate(question)
                            for question in current_values["feedback_questions"]
                        ],
                        **(
                            {"service_hours": event.service_hours}
                            if service_hours_requires_approval
                            else {}
                        ),
                        "skill_ids": [link.skill_id for link in event.skill_links],
                        "focus_area_ids": [
                            link.focus_area_id for link in event.focus_area_links
                        ],
                        "sdg_ids": [link.sdg_id for link in event.sdg_links],
                        "gnh_pillar_ids": [
                            link.gnh_pillar_id for link in event.gnh_pillar_links
                        ],
                        "attachment_file_ids": [
                            link.file_id for link in event.file_links
                        ],
                        "banner_file_id": event.banner_file_id,
                        "banner_theme": event.banner_theme,
                    }
                )
                await _apply_input(db, event, safe_data, actor_id)
                _validate_publish_ready(event)
                request = EventApprovalRequest(
                    event_id=event.id,
                    submitted_by_user_id=actor_id,
                    request_type="CHANGE",
                    proposed_data=data.model_dump(mode="json"),
                    status="PENDING",
                    submitted_at=now,
                )
                event.approval_requests.append(request)
                await db.flush()
                await capture(
                    db,
                    actor_user_id=actor_id,
                    action="EVENT_CHANGE_REQUESTED",
                    entity_type="event",
                    entity_id=event.id,
                    target={"name": event.title},
                    changes={
                        "request_id": str(request.id),
                        "changed_fields": protected_changes,
                    },
                )
                approver_ids = await _event_approval_recipients(db)
                await _notify_recipients(
                    db,
                    NotificationSend(
                        type="EVENT_CHANGE_APPROVAL_REQUESTED",
                        category="EVENT",
                        title="Published event changes need review",
                        body=f"Proposed changes to {event.title} are waiting for approval.",
                        recipient_ids=[approver_ids[0]] if approver_ids else [actor_id],
                        channels=["IN_APP", "EMAIL"],
                        action_path=f"/dashboard/events/{event.id}",
                        email_subject=subject_line(
                            f"Event changes need review: {event.title}"
                        ),
                        email_body=f"Proposed changes to {event.title} are waiting for approval.",
                        idempotency_key=f"event-change-approval-request:{request.id}",
                    ),
                    approver_ids,
                )
            else:
                await _apply_input(db, event, data, actor_id)
                _validate_publish_ready(event)
            if (
                service_hours_changed
                and not service_hours_requires_approval
                and data.service_hours is not None
            ):
                registrations = (
                    await db.scalars(
                        select(EventRegistration).where(
                            EventRegistration.event_id == event.id,
                            EventRegistration.status == "REGISTERED",
                            EventRegistration.attendance_status == "PRESENT",
                        )
                    )
                ).all()
                for registration in registrations:
                    await verify_attendance_hours(db, event, registration, actor_id)
            await _audit_event_edit(db, event, actor_id, before_edit)
            await _notify_volunteers_of_edit(db, event, actor_id, before_edit)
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
        return event_read(saved, can_co_manage=can_co_manage)
    if event.status not in {"DRAFT", "REJECTED"}:
        raise HTTPException(409, "Only draft or rejected events can be edited")
    feedback_questions_locked = bool(
        await db.scalar(
            select(func.count(EventFeedback.id)).where(
                EventFeedback.event_id == event.id
            )
        )
    )
    if feedback_questions_locked and [
        question.model_dump(mode="json") for question in data.feedback_questions
    ] != (event.feedback_questions or []):
        raise HTTPException(
            409, "Feedback questions are locked because a volunteer has responded"
        )
    try:
        await _apply_input(db, event, data, actor_id)
        await _audit_event_edit(db, event, actor_id, before_edit)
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
    return event_read(saved, feedback_questions_locked=feedback_questions_locked)


async def _change_field_value(
    db: AsyncSession, event: Event, data: EventDraftInput, field: str
) -> EventChangeFieldRead:
    current = _event_change_current_values(event)
    proposed = {name: getattr(data, name) for name in APPROVAL_REQUIRED_EVENT_FIELDS}
    proposed["service_hours"] = data.service_hours
    current_value = current[field]
    proposed_value = proposed[field]

    async def display(value, *, proposed_value: bool = False) -> str:
        if value is None or value == "":
            return "Not set"
        if field == "event_type_id":
            if not proposed_value:
                return event.event_type.name
            name = await db.scalar(select(EventType.name).where(EventType.id == value))
            return name or "Unavailable event type"
        if field in {"start_at", "end_at", "registration_closes_at"}:
            return value.astimezone(ZoneInfo(event.timezone_name)).strftime(
                "%b %d, %Y %I:%M %p"
            )
        if field == "venue_name":
            return " ".join(unescape(re.sub(r"<[^>]*>", " ", str(value))).split())
        if field == "sessions":
            if not value:
                return "No separate daily sessions"
            timezone = ZoneInfo(
                data.timezone_name if proposed_value else event.timezone_name
            )
            details = []
            for index, session in enumerate(value[:8], start=1):
                if isinstance(session, dict):
                    start_at = session["start_at"]
                    end_at = session["end_at"]
                    hours = session["service_hours"]
                else:
                    start_at = session.start_at
                    end_at = session.end_at
                    hours = session.service_hours
                local_start = start_at.astimezone(timezone)
                local_end = end_at.astimezone(timezone)
                details.append(
                    f"Day {index}, {local_start:%b %d}: "
                    f"{local_start:%I:%M %p}–{local_end:%I:%M %p}, {hours} hours"
                )
            if len(value) > len(details):
                details.append(f"and {len(value) - len(details)} more days")
            return "; ".join(details)
        if field == "organization_ids":
            names = (
                [link.organization.name for link in event.organization_links]
                if not proposed_value
                else list(
                    await db.scalars(
                        select(Organization.name).where(Organization.id.in_(value))
                    )
                )
                if value
                else []
            )
            return ", ".join(names) or "None"
        if field == "dzongkhag_ids":
            names = (
                [link.dzongkhag.name for link in event.dzongkhag_links]
                if not proposed_value
                else list(
                    await db.scalars(
                        select(Location.name).where(Location.id.in_(value))
                    )
                )
                if value
                else []
            )
            return ", ".join(names) or "None"
        if field == "audience_user_ids":
            if not value:
                return "None"
            return (
                ", ".join(
                    await db.scalars(
                        select(User.username)
                        .where(User.id.in_(value))
                        .order_by(User.username)
                    )
                )
                or "Unavailable users"
            )
        if field == "feedback_questions":
            questions = (
                current_value
                if not proposed_value
                else [question.model_dump(mode="json") for question in value]
            )
            return "\n".join(question.get("prompt", "") for question in questions)
        if field == "allowed_gender":
            return str(value).replace("_", " ").title()
        if field == "participation_format":
            return str(value).replace("_", " ").title()
        if field == "visibility_scope":
            return "All volunteers" if value == "ALL_VOLUNTEERS" else "Restricted"
        if field == "allowance_provided":
            return "Yes" if value else "No"
        if field == "allowance_amount":
            return f"Nu. {value}"
        if field == "allowance_payment_basis":
            return str(value).replace("_", " ").title()
        if field in {"min_age", "max_age"}:
            return str(value)
        if field == "timezone_name":
            return str(value)
        return str(value)

    current_text = await display(current_value)
    proposed_text = await display(proposed_value, proposed_value=True)
    label = EVENT_CHANGE_FIELD_LABELS[field]
    if field in {"min_age", "max_age"}:
        current_text = (
            f"{current['min_age'] if current['min_age'] is not None else 'No minimum'} – "
            f"{current['max_age'] if current['max_age'] is not None else 'No maximum'}"
        )
        proposed_text = (
            f"{proposed['min_age'] if proposed['min_age'] is not None else 'No minimum'} – "
            f"{proposed['max_age'] if proposed['max_age'] is not None else 'No maximum'}"
        )
        label = "Volunteer age range"
    return EventChangeFieldRead(
        label=label,
        current_value=current_text,
        proposed_value=proposed_text,
    )


async def get_event_change_request(
    db: AsyncSession, event_id: uuid.UUID, actor_id: uuid.UUID
) -> EventChangeRequestRead | None:
    event = await get_event(db, event_id)
    if event is None:
        raise HTTPException(404, "Event not found")
    from app.modules.permissions.repositories import get_user_permission_codes

    permissions = await get_user_permission_codes(db, actor_id)
    await require_event_visible(
        db,
        event,
        actor_id,
        is_admin="events.manage_all" in permissions,
        can_review="events.approve" in permissions,
    )
    request = next(
        (
            item
            for item in event.approval_requests
            if item.request_type == "CHANGE" and item.status == "PENDING"
        ),
        None,
    )
    if request is None or request.proposed_data is None:
        return None
    proposal = EventDraftInput.model_validate(request.proposed_data)
    changed_fields = _changed_approval_fields(event, proposal)
    fields: list[EventChangeFieldRead] = []
    seen: set[str] = set()
    for field in changed_fields:
        if field in {"min_age", "max_age"}:
            if "age_range" in seen:
                continue
            seen.add("age_range")
            field = "min_age"
        fields.append(await _change_field_value(db, event, proposal, field))
    return EventChangeRequestRead(
        request_id=request.id,
        event_id=event.id,
        submitted_by_user_id=request.submitted_by_user_id,
        submitted_at=request.submitted_at,
        fields=fields,
    )


async def review_event_change_request(
    db: AsyncSession,
    event_id: uuid.UUID,
    data: EventChangeReviewInput,
    actor_id: uuid.UUID,
) -> EventRead:
    event = await get_event(db, event_id, lock=True)
    if event is None:
        raise HTTPException(404, "Event not found")
    request = next(
        (
            item
            for item in event.approval_requests
            if item.id == data.request_id
            and item.request_type == "CHANGE"
            and item.status == "PENDING"
        ),
        None,
    )
    if request is None or request.proposed_data is None:
        raise HTTPException(404, "Pending event change request not found")
    now = datetime.now(UTC)
    if data.decision == "REJECT" and len((data.comment or "").strip()) < 3:
        raise HTTPException(422, "Enter a review reason with at least 3 characters")
    if data.decision == "APPROVE":
        if event.approval_status != "APPROVED":
            raise HTTPException(
                409,
                "This event does not require approval for published changes",
            )
        if event.status != "OPEN" or event.start_at is None or event.start_at <= now:
            raise HTTPException(
                409,
                "This event change request can no longer be approved because the event has started",
            )
        proposal = _apply_audience_policy(
            EventDraftInput.model_validate(request.proposed_data),
            await get_submission_policy(
                db,
                event.created_by_user_id
                if await repo.co_managed_event_ids(
                    db, request.submitted_by_user_id, [event.id]
                )
                else request.submitted_by_user_id,
            ),
        )
        await _validate_published_edit(db, event, proposal, now, actor_id)
        before_edit = _audit_event_values(event)
        try:
            await _apply_input(
                db,
                event,
                proposal,
                actor_id,
                file_owner_id=request.submitted_by_user_id,
            )
            _validate_publish_ready(event)
            await _audit_event_edit(db, event, actor_id, before_edit)
        except HTTPException:
            await db.rollback()
            raise
        except IntegrityError:
            await db.rollback()
            raise HTTPException(
                409, "The proposed event changes could not be applied"
            ) from None
    action = "APPROVED" if data.decision == "APPROVE" else "REJECTED"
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
    await capture(
        db,
        actor_user_id=actor_id,
        action=f"EVENT_CHANGE_{action}",
        entity_type="event",
        entity_id=event.id,
        changes={"request_id": str(request.id), "from": "PENDING", "to": action},
    )
    await mark_requests_handled(db, [f"event-change-approval-request:{request.id}"])
    if action == "APPROVED":
        await _notify_volunteers_of_edit(db, event, actor_id, before_edit)
        if request.submitted_by_user_id != actor_id:
            await _notify_recipients(
                db,
                NotificationSend(
                    type="EVENT_CHANGE_APPROVED",
                    category="EVENT",
                    title="Event changes approved",
                    body=f'YDF approved your proposed changes to "{event.title}". The event now shows them.',
                    recipient_ids=[request.submitted_by_user_id],
                    channels=["IN_APP"],
                    action_path=f"/dashboard/events/{event.id}",
                    idempotency_key=f"event-change-approved:{request.id}:proposer",
                ),
                [request.submitted_by_user_id],
            )
    elif request.submitted_by_user_id != actor_id:
        body = f'YDF did not approve your proposed changes to "{event.title}". Reviewer comment: {(data.comment or "").strip()}'
        await _notify_recipients(
            db,
            NotificationSend(
                type="EVENT_CHANGE_REJECTED",
                category="EVENT",
                title="Event changes not approved",
                body=body,
                recipient_ids=[request.submitted_by_user_id],
                channels=["IN_APP", "EMAIL"],
                action_path=f"/dashboard/events/{event.id}",
                email_subject=subject_line(
                    f"Event changes not approved: {event.title}"
                ),
                email_body=body,
                idempotency_key=f"event-change-rejected:{request.id}",
            ),
            [request.submitted_by_user_id],
        )
    await db.commit()
    saved = await get_event(db, event_id)
    assert saved is not None
    return event_read(saved)


def _validate_publish_ready(event: Event) -> None:
    if not event.start_at or not event.end_at:
        raise HTTPException(422, "Add the event schedule before submitting")
    if not event.registration_closes_at:
        raise HTTPException(422, "Set a registration deadline before submitting")
    if event.registration_closes_at > event.start_at:
        raise HTTPException(
            422, "Registration deadline cannot be after the event starts"
        )
    if event.service_hours is None:
        raise HTTPException(422, "Set the credited service hours before submitting")
    if event.allowance_provided and (
        event.allowance_amount is None or event.allowance_payment_basis is None
    ):
        raise HTTPException(
            422, "Set the allowance amount and payment basis before submitting"
        )
    if event.visibility_scope == "RESTRICTED" and not (
        event.organization_links or event.dzongkhag_links or event.audience_user_links
    ):
        raise HTTPException(
            422, "Select at least one Organization / Institution, Dzongkhag, or user"
        )
    if event.participation_format in {"IN_PERSON", "HYBRID"} and not (
        event.venue_name or event.address
    ):
        raise HTTPException(422, "Add a venue or meeting point before submitting")
    if event.participation_format in {"VIRTUAL", "HYBRID"}:
        if not event.meeting_platform or not event.meeting_link:
            raise HTTPException(
                422, "Add a meeting platform and link before submitting"
            )
        if event.meeting_platform == "OTHER" and not event.meeting_platform_name:
            raise HTTPException(
                422, "Name the other meeting platform before submitting"
            )


# Publishing needs the start this far ahead, so volunteers can still see and
# register for a same-day event.
MINIMUM_START_LEAD = timedelta(minutes=30)


def _validate_publication_window(
    event: Event, now: datetime, *, lead: timedelta = timedelta(0)
) -> None:
    if event.start_at is None or event.start_at <= now:
        raise HTTPException(409, "Set a future start time before publishing")
    if event.start_at < now + lead:
        raise HTTPException(
            409,
            f"Set a start time at least {int(lead.total_seconds() // 60)} minutes "
            "from now before publishing",
        )
    if event.registration_closes_at is None or event.registration_closes_at <= now:
        raise HTTPException(409, "Set a future registration deadline before publishing")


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
    policy = await get_submission_policy(db, actor_id)
    _set_publication_scope(event, policy)
    _validate_publish_ready(event)
    now = datetime.now(UTC)
    _validate_publication_window(event, now, lead=MINIMUM_START_LEAD)
    await check_coordinators(db, event, actor_id)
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
        db.add(
            WorkflowEvent(
                topic="event_submission.REVIEW_REQUIRED",
                payload={"entity_id": str(event.id)},
            )
        )
    else:
        event.status = "OPEN"
        event.approval_status = "NOT_SUBMITTED"
        event.published_at = now
    await capture(
        db,
        actor_user_id=actor_id,
        action="EVENT_SUBMITTED"
        if event.status == "PENDING_APPROVAL"
        else "EVENT_PUBLISHED",
        entity_type="event",
        entity_id=event.id,
        target={"name": event.title},
        changes={"status": event.status},
    )
    await db.commit()
    saved = await get_event(db, event_id)
    assert saved is not None
    return event_read(saved)


async def _registration_event(
    db: AsyncSession, event_id: uuid.UUID, actor_id: uuid.UUID, now: datetime
) -> Event:
    event = await get_event(db, event_id, lock=True)
    if event is None:
        raise HTTPException(404, "Event not found")
    await require_event_management_access(db, event, actor_id)
    if (
        event.status != "OPEN"
        or event.published_at is None
        or event.cancelled_at is not None
        or event.start_at is None
        or event.start_at <= now
    ):
        raise HTTPException(
            409, "Registration can only change for upcoming published events"
        )
    if any(
        request.request_type == "CHANGE" and request.status == "PENDING"
        for request in event.approval_requests
    ):
        raise HTTPException(
            409, "Resolve the pending change request before changing registration"
        )
    return event


async def close_event_registration(
    db: AsyncSession, event_id: uuid.UUID, actor_id: uuid.UUID
) -> EventRead:
    """Stop new registrations now; current registrations and the waitlist stay."""
    now = datetime.now(UTC)
    event = await _registration_event(db, event_id, actor_id, now)
    if event.registration_closes_at is None or event.registration_closes_at <= now:
        raise HTTPException(409, "Registration is already closed")
    scheduled = event.registration_closes_at
    event.registration_scheduled_closes_at = scheduled
    event.registration_closes_at = now
    await capture(
        db,
        actor_user_id=actor_id,
        action="REGISTRATION_CLOSED",
        entity_type="event",
        entity_id=event.id,
        changes={"scheduled_closes_at": scheduled.isoformat()},
    )
    await db.commit()
    saved = await get_event(db, event_id)
    assert saved is not None
    return event_read(saved)


async def reopen_event_registration(
    db: AsyncSession, event_id: uuid.UUID, actor_id: uuid.UUID
) -> EventRead:
    """Restore the deadline held back by closing registration early."""
    now = datetime.now(UTC)
    event = await _registration_event(db, event_id, actor_id, now)
    scheduled = event.registration_scheduled_closes_at
    if scheduled is None:
        raise HTTPException(
            409,
            "Registration was not closed early. Edit the event to change its deadline.",
        )
    start_at = event.start_at
    assert start_at is not None  # Checked by _registration_event.
    if scheduled <= now or scheduled > start_at:
        raise HTTPException(
            409,
            "The original registration deadline no longer fits the event. Edit the event to set a new deadline.",
        )
    event.registration_closes_at = scheduled
    event.registration_scheduled_closes_at = None
    await capture(
        db,
        actor_user_id=actor_id,
        action="REGISTRATION_REOPENED",
        entity_type="event",
        entity_id=event.id,
        changes={"registration_closes_at": scheduled.isoformat()},
    )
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
    publication_requests = [
        item for item in event.approval_requests if item.request_type == "PUBLICATION"
    ]
    if not publication_requests:
        raise HTTPException(409, "Event approval request was not found")
    request = max(publication_requests, key=lambda row: row.submitted_at)
    action = "APPROVED" if data.decision == "APPROVE" else "REJECTED"
    if action == "APPROVED":
        _set_publication_scope(
            event, await get_submission_policy(db, event.created_by_user_id)
        )
        _validate_publish_ready(event)
        _validate_publication_window(event, datetime.now(UTC))
        await check_coordinators(db, event, actor_id)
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
    await capture(
        db,
        actor_user_id=actor_id,
        action=f"EVENT_{action}",
        entity_type="event",
        entity_id=event.id,
        changes={
            "request_id": str(request.id),
            "from": "PENDING_APPROVAL",
            "to": event.status,
        },
    )
    await mark_review_handled(db, "event_submission", event.id)
    decision_label = "approved" if action == "APPROVED" else "rejected"
    notification_body = f'YDF {decision_label} your event "{event.title}".'
    if action == "APPROVED":
        notification_body += " It is now published."
    if data.comment and data.comment.strip():
        notification_body += f" Reviewer comment: {data.comment.strip()}"
    await _notify_recipients(
        db,
        NotificationSend(
            type=f"EVENT_{action}",
            category="EVENT",
            title=f"Event {decision_label} by YDF",
            body=notification_body,
            recipient_ids=[event.created_by_user_id],
            channels=["IN_APP", "EMAIL"],
            action_path=f"/dashboard/events/{event.id}",
            email_subject=subject_line(f"Event {decision_label}: {event.title}"),
            email_body=notification_body,
            idempotency_key=f"event-review:{request.id}:{action.lower()}",
        ),
        [event.created_by_user_id],
    )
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
    if _event_status(event, 0) not in {"OPEN", "PENDING_APPROVAL"}:
        raise HTTPException(409, "Only a published or pending event can be cancelled")
    event.status = "CANCELLED"
    event.cancelled_at = datetime.now(UTC)
    event.cancellation_reason = data.reason
    recipient_ids = list(
        await db.scalars(
            select(distinct(EventRegistration.volunteer_user_id)).where(
                EventRegistration.event_id == event.id,
                EventRegistration.status.in_(["REGISTERED", "WAITLISTED"]),
            )
        )
    )
    if recipient_ids:
        reason = data.reason.strip()
        if len(reason) > 9000:
            reason = reason[:8999].rstrip() + "…"
        notification_body = f'The event "{event.title}" was cancelled. Reason: {reason}'
        await _notify_recipients(
            db,
            NotificationSend(
                type="EVENT_CANCELLED",
                category="EVENT",
                title="Event cancelled",
                body=notification_body,
                recipient_ids=[recipient_ids[0]],
                channels=["IN_APP", "EMAIL"],
                email_subject=subject_line(f"Event cancelled: {event.title}"),
                email_body=notification_body,
                action_path="/dashboard/volunteer-events",
                idempotency_key=f"event-cancelled:{event.id}",
            ),
            recipient_ids,
            urgent=True,
        )
    await mark_review_handled(db, "event_submission", event.id)
    await mark_requests_handled(
        db,
        [
            f"event-change-approval-request:{item.id}"
            for item in event.approval_requests
            if item.request_type == "CHANGE"
        ],
    )
    await capture(
        db,
        actor_user_id=actor_id,
        action="EVENT_CANCELLED",
        entity_type="event",
        entity_id=event.id,
        target={"name": event.title},
        changes={"status": event.status},
    )
    await db.commit()
    saved = await get_event(db, event_id)
    assert saved is not None
    return event_read(saved)


async def archive_event(
    db: AsyncSession, event_id: uuid.UUID, actor_id: uuid.UUID
) -> EventRead:
    event = await get_event(db, event_id, lock=True)
    if event is None:
        raise HTTPException(404, "Event not found")
    await _require_owner_or_admin(db, event, actor_id)
    # Finalizing (stored as ARCHIVED) locks attendance and service hours. A
    # cancelled event is already locked, so finalizing it would add nothing.
    if event_read(event).status != "COMPLETED":
        raise HTTPException(409, "Only completed events can be finalized")
    await _flag_missing_checkouts_for_review(db, event)
    unresolved_reviews = await db.scalar(
        select(
            exists().where(
                EventRegistration.event_id == event.id,
                EventRegistration.status == "REGISTERED",
                undeleted_user_exists(EventRegistration.volunteer_user_id),
                EventRegistration.attendance_review_required.is_(True),
            )
        )
    )
    if unresolved_reviews:
        raise HTTPException(
            409,
            "Resolve attendance records requiring coordinator review before finalizing",
        )
    await mark_finalized(db, event, actor_id)
    await db.commit()
    saved = await get_event(db, event_id)
    assert saved is not None
    return event_read(saved)


async def protected_event_ids(
    db: AsyncSession, event_ids: list[uuid.UUID]
) -> set[uuid.UUID]:
    if not event_ids:
        return set()
    records = (
        EventRegistration,
        EventFeedback,
        EventReport,
        ServiceHourRecord,
        CoordinatorServiceContribution,
        EventCertificate,
        EventCertificateRequest,
    )
    return set(
        await db.scalars(
            select(Event.id).where(
                Event.id.in_(event_ids),
                or_(
                    *(
                        exists().where(record.event_id == Event.id)
                        for record in records
                    ),
                    select(EventSessionFile.file_id)
                    .select_from(EventSessionFile)
                    .join(
                        EventSession,
                        EventSession.id == EventSessionFile.event_session_id,
                    )
                    .where(EventSession.event_id == Event.id)
                    .exists(),
                ),
            )
        )
    )


async def unpublish_event(
    db: AsyncSession, event_id: uuid.UUID, actor_id: uuid.UUID
) -> EventRead:
    event = await get_event(db, event_id, lock=True)
    if event is None:
        raise HTTPException(404, "Event not found")
    await _require_owner_or_admin(db, event, actor_id)
    if (
        event.status != "OPEN"
        or event.published_at is None
        or event.start_at is None
        or event.start_at <= datetime.now(UTC)
    ):
        raise HTTPException(409, "Only upcoming published events can be unpublished")
    if await protected_event_ids(db, [event.id]):
        raise HTTPException(
            409,
            "This event has registration history or event records. Use cancellation if the event will no longer take place.",
        )
    if any(request.status == "PENDING" for request in event.approval_requests):
        raise HTTPException(409, "Resolve the pending review before unpublishing")
    event.status = "DRAFT"
    event.approval_status = "NOT_SUBMITTED"
    event.published_at = None
    await capture(
        db,
        actor_user_id=actor_id,
        action="EVENT_UNPUBLISHED",
        entity_type="event",
        entity_id=event.id,
        target={"name": event.title},
        changes={"status": event.status},
    )
    await db.commit()
    saved = await get_event(db, event_id)
    assert saved is not None
    return event_read(saved)


async def delete_event(
    db: AsyncSession,
    event_id: uuid.UUID,
    actor_id: uuid.UUID,
    *,
    drafts_only: bool = False,
) -> None:
    event = await get_event(db, event_id, lock=True)
    if event is None or (
        event.status == "REJECTED" and event.created_by_user_id != actor_id
    ):
        raise HTTPException(404, "Event not found")
    await _require_owner_or_admin(db, event, actor_id)
    if drafts_only and event.status not in {"DRAFT", "REJECTED"}:
        raise HTTPException(409, "Only draft or rejected events can be deleted here")
    if event.status in {"ARCHIVED", "PENDING_APPROVAL"} or (
        event.status != "CANCELLED"
        and any(request.status == "PENDING" for request in event.approval_requests)
    ):
        raise HTTPException(409, "This event cannot be deleted in its current state")
    if await protected_event_ids(db, [event.id]):
        raise HTTPException(
            409,
            "This event has registration history or event records and cannot be deleted",
        )
    try:
        await capture(
            db,
            actor_user_id=actor_id,
            action="DELETED",
            entity_type="event",
            entity_id=event.id,
            changes={"before": {"status": event.status}, "after": None},
        )
        await db.delete(event)
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            409, "This event has related records and cannot be deleted"
        ) from None
