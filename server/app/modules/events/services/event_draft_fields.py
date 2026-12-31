"""Applying what an organizer entered to a draft event."""

import uuid
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy import exists, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.event_types.models.event_type import EventType
from app.modules.events.models import (
    Event,
    EventAudienceUser,
    EventDzongkhag,
    EventFile,
    EventFocusArea,
    EventGnhPillar,
    EventOrganization,
    EventRequiredSkill,
    EventSdg,
    EventSession,
    EventSessionAttendance,
    EventSessionFile,
)
from app.modules.events.schemas import EventDraftInput
from app.modules.events.services.event_reports import MAX_EVENT_REPORT_IMAGE_SIZE
from app.modules.files.constants import GENERAL_PRIVATE_IMAGE, FileStatus
from app.modules.files.models.file import File
from app.modules.files.services.common import capture_file
from app.modules.focus_areas.models.focus_area import FocusArea
from app.modules.gnh_pillars.models.gnh_pillar import GnhPillar
from app.modules.locations.models.country import Country
from app.modules.locations.models.location import Location
from app.modules.locations.models.location_type import LocationType
from app.modules.organizations.models.organization import Organization
from app.modules.organizations.models.organization_type import OrganizationType
from app.modules.sdgs.models.sdg import Sdg
from app.modules.skills.models.skill import Skill
from app.modules.users.models import User, UserStatus

MAX_EVENT_FILE_SIZE = 10 * 1024 * 1024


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


async def _require_active_places(
    db: AsyncSession,
    data: EventDraftInput,
) -> None:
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


async def _apply_schedule(
    db: AsyncSession,
    event: Event,
    data: EventDraftInput,
) -> None:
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


async def _apply_banner(
    db: AsyncSession,
    event: Event,
    data: EventDraftInput,
    actor_id: uuid.UUID,
    uploader_id: uuid.UUID,
) -> None:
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


async def _apply_audience_users(
    db: AsyncSession,
    event: Event,
    data: EventDraftInput,
) -> None:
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


async def _apply_attachments(
    db: AsyncSession,
    event: Event,
    data: EventDraftInput,
    actor_id: uuid.UUID,
    uploader_id: uuid.UUID,
) -> None:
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


async def apply_input(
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
    await _require_active_places(db, data)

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
    await _apply_schedule(db, event, data)

    await _apply_banner(db, event, data, actor_id, uploader_id)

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

    await _apply_audience_users(db, event, data)

    await _apply_attachments(db, event, data, actor_id, uploader_id)
