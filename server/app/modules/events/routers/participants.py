import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Form, HTTPException, Query, Response, UploadFile
from fastapi import File as FastAPIFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.modules.audit.services.capture import record_access
from app.modules.events.repositories import events as events_repo
from app.modules.events.routers.common import event_export_content_disposition
from app.modules.events.schemas import (
    EventAttendanceUpdateInput,
    EventBulkAttendanceInput,
    EventBulkAttendanceRead,
    EventRegistrationRead,
    EventSessionAttendanceSummaryRead,
    EventWaitlistPromotionInput,
    EventWaitlistPromotionRead,
)
from app.modules.events.services import attendance as attendance_service
from app.modules.events.services import attendance_imports as attendance_imports_service
from app.modules.events.services import event_access as event_access_service
from app.modules.events.services import (
    participant_exports as participant_exports_service,
)
from app.modules.events.services import participants as participants_service
from app.modules.events.services import waitlist as waitlist_service
from app.modules.events.services.participant_avatars import (
    attach_participant_avatar_url,
)
from app.modules.files.policies.access import FileActor
from app.modules.files.routers.dependencies import get_file_actor, get_file_service
from app.modules.files.services.files import FileService
from app.modules.permissions.services import require_permission
from app.modules.users.models import User
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    pagination_params,
)

router = APIRouter(prefix="/api/v1/events", tags=["events"])


@router.get(
    "/{event_id}/participants",
    response_model=PaginatedApiResponse[EventRegistrationRead],
)
async def event_participants(
    event_id: uuid.UUID,
    response: Response,
    actor: User = Depends(require_permission("registrations.read")),
    session: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
    file_actor: FileActor = Depends(get_file_actor),
    files: FileService = Depends(get_file_service),
    search: str | None = Query(default=None, max_length=255),
    attendance_status: Literal["NOT_MARKED", "PRESENT", "ABSENT", "REVIEW_REQUIRED"]
    | None = None,
    registration_status: Literal["REGISTERED", "WAITLISTED", "CANCELLED"] | None = None,
    session_id: uuid.UUID | None = None,
) -> PaginatedApiResponse[EventRegistrationRead]:
    response.headers["Cache-Control"] = "no-store"
    from app.modules.permissions.repositories import get_user_permission_codes

    if "events.read" not in await get_user_permission_codes(session, actor.id):
        raise HTTPException(403, "Missing required permission: events.read")
    event = await events_repo.get_event(session, event_id)
    if event is None:
        raise HTTPException(404, "Event not found")
    is_admin, can_review = await event_access_service.event_visibility_context(
        session, actor.id
    )
    await event_access_service.require_event_visible(
        session,
        event,
        actor.id,
        is_admin=is_admin,
        can_review=can_review,
        read_only=True,
    )
    participants, meta = await participants_service.list_event_participants(
        session,
        event,
        pagination,
        search=search,
        attendance_status=attendance_status,
        registration_status=registration_status,
        session_id=session_id,
    )
    for participant in participants:
        await attach_participant_avatar_url(session, participant, file_actor, files)
    return PaginatedApiResponse(
        message="Event participants retrieved successfully",
        data=participants,
        meta=meta,
    )


@router.post(
    "/{event_id}/waitlist/promote",
    response_model=ApiResponse[EventWaitlistPromotionRead],
)
async def promote_event_waitlist(
    event_id: uuid.UUID,
    data: EventWaitlistPromotionInput,
    response: Response,
    actor: User = Depends(require_permission("checkins.record")),
    session: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[EventWaitlistPromotionRead]:
    response.headers["Cache-Control"] = "no-store"
    from app.modules.permissions.repositories import get_user_permission_codes

    permissions = await get_user_permission_codes(session, actor.id)
    if not {"events.read", "registrations.read"}.issubset(permissions):
        raise HTTPException(403, "Participant access required")
    if data.increase_capacity and "events.update" not in permissions:
        raise HTTPException(
            403, "Event editing permission is required to increase capacity"
        )
    promoted = await waitlist_service.promote_waitlist_prefix(
        session, event_id, actor.id, data, settings=settings
    )
    return ApiResponse(
        message="Waitlist promotion completed",
        data=promoted,
    )


@router.get("/{event_id}/participants/export")
async def export_event_participants(
    event_id: uuid.UUID,
    file_format: Literal["csv", "xlsx"] = Query(default="xlsx", alias="format"),
    actor: User = Depends(require_permission("registrations.read")),
    session: AsyncSession = Depends(get_db),
    search: str | None = Query(default=None, max_length=255),
    attendance_status: Literal["NOT_MARKED", "PRESENT", "ABSENT", "REVIEW_REQUIRED"]
    | None = None,
    registration_status: Literal["REGISTERED", "CANCELLED"] | None = None,
    session_id: uuid.UUID | None = None,
) -> Response:
    from app.modules.permissions.repositories import get_user_permission_codes

    if "events.read" not in await get_user_permission_codes(session, actor.id):
        raise HTTPException(403, "Missing required permission: events.read")
    event = await events_repo.get_event(session, event_id)
    if event is None:
        raise HTTPException(404, "Event not found")
    is_admin, can_review = await event_access_service.event_visibility_context(
        session, actor.id
    )
    await event_access_service.require_event_visible(
        session,
        event,
        actor.id,
        is_admin=is_admin,
        can_review=can_review,
        read_only=True,
    )
    content = await participant_exports_service.export_event_participants(
        session,
        event,
        file_format=file_format,
        search=search,
        attendance_status=attendance_status,
        registration_status=registration_status,
        session_id=session_id,
    )
    await record_access(
        session,
        actor.id,
        "EVENT_PARTICIPANTS_EXPORTED",
        "event",
        event_id,
        {"format": file_format},
    )
    selected_session = next(
        (item for item in event.sessions if item.id == session_id), None
    )
    export_description = (
        f"Attendance day {selected_session.session_order + 1} - "
        f"{selected_session.session_date.isoformat()}"
        if selected_session is not None
        else "Attendance roster"
    )
    media_type = (
        "text/csv; charset=utf-8"
        if file_format == "csv"
        else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    response = Response(
        content=content,
        media_type=media_type,
        headers={
            "Cache-Control": "no-store",
            "Content-Disposition": event_export_content_disposition(
                event.title, export_description, file_format
            ),
            "X-Content-Type-Options": "nosniff",
        },
    )
    return response


@router.get(
    "/{event_id}/participants/attendance-summary",
    response_model=ApiResponse[EventSessionAttendanceSummaryRead],
)
async def event_session_attendance_summary(
    event_id: uuid.UUID,
    session_id: uuid.UUID,
    response: Response,
    actor: User = Depends(require_permission("registrations.read")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventSessionAttendanceSummaryRead]:
    response.headers["Cache-Control"] = "no-store"
    from app.modules.permissions.repositories import get_user_permission_codes

    if "events.read" not in await get_user_permission_codes(session, actor.id):
        raise HTTPException(403, "Missing required permission: events.read")
    event = await events_repo.get_event(session, event_id)
    if event is None:
        raise HTTPException(404, "Event not found")
    is_admin, can_review = await event_access_service.event_visibility_context(
        session, actor.id
    )
    await event_access_service.require_event_visible(
        session,
        event,
        actor.id,
        is_admin=is_admin,
        can_review=can_review,
        read_only=True,
    )
    summary = await attendance_service.event_session_attendance_summary(
        session, event, session_id
    )
    return ApiResponse(
        message="Session attendance summary retrieved successfully",
        data=summary,
    )


@router.get(
    "/{event_id}/participants/{registration_id}",
    response_model=ApiResponse[EventRegistrationRead],
)
async def get_event_participant(
    event_id: uuid.UUID,
    registration_id: uuid.UUID,
    response: Response,
    actor: User = Depends(require_permission("registrations.read")),
    session: AsyncSession = Depends(get_db),
    file_actor: FileActor = Depends(get_file_actor),
    files: FileService = Depends(get_file_service),
) -> ApiResponse[EventRegistrationRead]:
    response.headers["Cache-Control"] = "no-store"
    from app.modules.permissions.repositories import get_user_permission_codes

    if "events.read" not in await get_user_permission_codes(session, actor.id):
        raise HTTPException(403, "Missing required permission: events.read")
    event = await events_repo.get_event(session, event_id)
    if event is None:
        raise HTTPException(404, "Event not found")
    is_admin, can_review = await event_access_service.event_visibility_context(
        session, actor.id
    )
    await event_access_service.require_event_visible(
        session,
        event,
        actor.id,
        is_admin=is_admin,
        can_review=can_review,
        read_only=True,
    )
    participant = await participants_service.read_event_participant(
        session, event, registration_id
    )
    await attach_participant_avatar_url(session, participant, file_actor, files)
    return ApiResponse(
        message="Event participant retrieved successfully",
        data=participant,
    )


@router.patch(
    "/{event_id}/participants/{registration_id}/attendance",
    response_model=ApiResponse[EventRegistrationRead],
)
async def update_participant_attendance(
    event_id: uuid.UUID,
    registration_id: uuid.UUID,
    data: EventAttendanceUpdateInput,
    response: Response,
    actor: User = Depends(require_permission("checkins.record")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventRegistrationRead]:
    response.headers["Cache-Control"] = "no-store"
    event = await events_repo.get_event(session, event_id, lock=True)
    if event is None:
        raise HTTPException(404, "Event not found")
    await event_access_service.require_event_management_access(session, event, actor.id)
    return ApiResponse(
        message="Participant attendance updated successfully",
        data=await attendance_service.update_participant_attendance(
            session, event, registration_id, data, actor.id
        ),
    )


@router.patch(
    "/{event_id}/participants/bulk-attendance",
    response_model=ApiResponse[EventBulkAttendanceRead],
)
async def bulk_update_participant_attendance(
    event_id: uuid.UUID,
    data: EventBulkAttendanceInput,
    response: Response,
    actor: User = Depends(require_permission("checkins.record")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventBulkAttendanceRead]:
    response.headers["Cache-Control"] = "no-store"
    event = await events_repo.get_event(session, event_id, lock=True)
    if event is None:
        raise HTTPException(404, "Event not found")
    await event_access_service.require_event_management_access(session, event, actor.id)
    updated_ids = await attendance_service.bulk_update_participant_attendance(
        session,
        event,
        data.registration_ids,
        data.action,
        actor.id,
        session_id=data.session_id,
    )
    return ApiResponse(
        message="Participant attendance updated successfully",
        data=EventBulkAttendanceRead(
            action=data.action,
            updated_count=len(updated_ids),
            updated_ids=updated_ids,
        ),
    )


@router.post("/{event_id}/participants/attendance/import")
async def import_participant_attendance(
    event_id: uuid.UUID,
    file: UploadFile = FastAPIFile(...),
    session_id: uuid.UUID | None = Form(None),
    actor: User = Depends(require_permission("checkins.record")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict[str, int | uuid.UUID | None]]:
    content = await file.read(5 * 1024 * 1024 + 1)
    rows = attendance_imports_service.parse_event_attendance_import(
        content, file.filename or "attendance.csv"
    )
    event = await events_repo.get_event(session, event_id, lock=True)
    if event is None:
        raise HTTPException(404, "Event not found")
    await event_access_service.require_event_management_access(session, event, actor.id)
    result = await attendance_imports_service.import_event_attendance(
        session, event, rows, actor.id, session_id=session_id
    )
    return ApiResponse(message="Attendance imported successfully", data=result)
