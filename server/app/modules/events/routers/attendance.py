import asyncio
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.events.repositories import events as events_repo
from app.modules.events.schemas import (
    EventAttendanceQrs,
    EventAttendanceScanInput,
    EventAttendanceScanRead,
    EventAttendanceStatusRead,
    EventSessionAttachmentInput,
    EventSessionAttachmentRead,
)
from app.modules.events.services import attendance as attendance_service
from app.modules.events.services import attendance_qr as attendance_qr_service
from app.modules.events.services import attendance_records as attendance_records_service
from app.modules.events.services import attendance_scans as attendance_scans_service
from app.modules.events.services import event_access as event_access_service
from app.modules.events.services.attendance_files import (
    attach_attendance_file,
    attendance_file_url,
    list_attendance_files,
)
from app.modules.files.policies.access import FileActor
from app.modules.files.routers.dependencies import get_file_actor, get_file_service
from app.modules.files.schemas.file import DownloadResponse
from app.modules.files.services.files import FileService
from app.modules.permissions.services import require_permission
from app.modules.users.models import User
from app.shared import ApiResponse

router = APIRouter(prefix="/api/v1/events", tags=["events"])


@router.get(
    "/{event_id}/sessions/{session_id}/attendance-attachments",
    response_model=ApiResponse[list[EventSessionAttachmentRead]],
)
async def list_session_attendance_attachments(
    event_id: uuid.UUID,
    session_id: uuid.UUID,
    response: Response,
    actor: User = Depends(require_permission("registrations.read")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[EventSessionAttachmentRead]]:
    response.headers["Cache-Control"] = "no-store"
    result = await list_attendance_files(session, event_id, session_id, actor.id)
    return ApiResponse(message="Attendance files retrieved successfully", data=result)


@router.post(
    "/{event_id}/sessions/{session_id}/attendance-attachments",
    response_model=ApiResponse[EventSessionAttachmentRead],
    status_code=status.HTTP_201_CREATED,
)
async def attach_session_attendance_file(
    event_id: uuid.UUID,
    session_id: uuid.UUID,
    data: EventSessionAttachmentInput,
    response: Response,
    actor: User = Depends(require_permission("checkins.record")),
    session: AsyncSession = Depends(get_db),
    file_actor: FileActor = Depends(get_file_actor),
    files: FileService = Depends(get_file_service),
) -> ApiResponse[EventSessionAttachmentRead]:
    response.headers["Cache-Control"] = "no-store"
    attachment = await attach_attendance_file(
        session,
        files,
        file_actor,
        event_id=event_id,
        session_id=session_id,
        file_id=data.file_id,
        actor_id=actor.id,
    )
    return ApiResponse(
        message="Attendance file attached successfully",
        data=attachment,
    )


@router.delete(
    "/{event_id}/sessions/{session_id}/attendance-attachments/{file_id}",
    response_model=ApiResponse[bool],
)
async def remove_session_attendance_file(
    event_id: uuid.UUID,
    session_id: uuid.UUID,
    file_id: uuid.UUID,
    response: Response,
    actor: User = Depends(require_permission("checkins.record")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[bool]:
    response.headers["Cache-Control"] = "no-store"
    # Lock the event first, matching attach and finalize, so removal cannot race
    # with finalizing.
    event = await events_repo.get_event(session, event_id, lock=True)
    if event is None or session_id not in {item.id for item in event.sessions}:
        raise HTTPException(404, "Event day not found")
    await event_access_service.require_event_management_access(session, event, actor.id)
    attendance_records_service.require_records_not_finalized(event)
    await attendance_service.remove_event_session_attendance_file(
        session, session_id, file_id, event, actor.id
    )
    return ApiResponse(message="Attendance file removed from this event day", data=True)


@router.get(
    "/{event_id}/sessions/{session_id}/attendance-attachments/{file_id}/download-url",
    response_model=ApiResponse[DownloadResponse],
)
async def get_session_attendance_file_download_url(
    event_id: uuid.UUID,
    session_id: uuid.UUID,
    file_id: uuid.UUID,
    response: Response,
    actor: User = Depends(require_permission("registrations.read")),
    file_actor: FileActor = Depends(get_file_actor),
    files: FileService = Depends(get_file_service),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[DownloadResponse]:
    response.headers["Cache-Control"] = "no-store"
    download = await attendance_file_url(
        session,
        files,
        file_actor,
        event_id=event_id,
        session_id=session_id,
        file_id=file_id,
        actor_id=actor.id,
    )
    return ApiResponse(
        message="Attendance file download link created successfully",
        data=download,
    )


@router.get("/{event_id}/attendance-qr", response_model=ApiResponse[EventAttendanceQrs])
async def get_event_attendance_qrs(
    event_id: uuid.UUID,
    response: Response,
    actor: User = Depends(require_permission("events.read")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventAttendanceQrs]:
    response.headers["Cache-Control"] = "no-store"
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
    return ApiResponse(
        message="Event attendance QR codes retrieved successfully",
        data=await asyncio.to_thread(attendance_qr_service.get_attendance_qrs, event),
    )


@router.post("/attendance/scan", response_model=ApiResponse[EventAttendanceScanRead])
async def scan_event_attendance(
    data: EventAttendanceScanInput,
    response: Response,
    actor: User = Depends(require_permission("activities.read")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventAttendanceScanRead]:
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        message="Event attendance recorded successfully",
        data=await attendance_scans_service.scan_event_attendance(
            session, data, actor.id
        ),
    )


@router.get(
    "/{event_id}/attendance/status",
    response_model=ApiResponse[EventAttendanceStatusRead],
)
async def my_event_attendance_status(
    event_id: uuid.UUID,
    response: Response,
    session_id: uuid.UUID | None = Query(default=None),
    actor: User = Depends(require_permission("activities.read")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventAttendanceStatusRead]:
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        message="Your event attendance status retrieved successfully",
        data=await attendance_scans_service.get_my_event_attendance_status(
            session, event_id, session_id, actor.id
        ),
    )
