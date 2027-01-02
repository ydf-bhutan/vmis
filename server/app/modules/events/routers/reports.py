import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.audit.services.capture import record_access
from app.modules.events.schemas import (
    EventReportInput,
    EventReportListRead,
    EventReportRead,
    EventReportSummary,
)
from app.modules.events.schemas.report import EventReportRevisionInput
from app.modules.events.services import event_report_views as event_report_views_service
from app.modules.events.services import event_reports as event_reports_service
from app.modules.events.services.event_files import report_attachment_url
from app.modules.files.policies.access import FileActor
from app.modules.files.routers.dependencies import get_file_actor, get_file_service
from app.modules.files.schemas.file import DownloadResponse
from app.modules.files.services.files import FileService
from app.modules.onboarding.services.common import (
    WorkflowActor,
    require_actor_permission,
)
from app.modules.permissions.services import require_permission
from app.modules.users.models import User
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    pagination_params,
)

router = APIRouter(prefix="/api/v1/events", tags=["events"])


@router.get("/reports/summary", response_model=ApiResponse[EventReportSummary])
async def event_report_summary(
    response: Response,
    actor: User = Depends(require_permission("events.read")),
    session: AsyncSession = Depends(get_db),
    search: str | None = Query(default=None, max_length=255),
    scope: Literal["all", "mine"] = "all",
) -> ApiResponse[EventReportSummary]:
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        data=await event_report_views_service.event_report_summary(
            session, actor.id, search, scope
        )
    )


@router.get(
    "/reports",
    response_model=PaginatedApiResponse[EventReportListRead],
)
async def list_submitted_event_reports(
    response: Response,
    actor: User = Depends(require_permission("events.read")),
    session: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
    search: str | None = Query(default=None, max_length=255),
    event_status: Literal["OPEN", "FULL", "COMPLETED", "ARCHIVED"] | None = None,
    report_status: Literal[
        "NOT_SUBMITTED", "DRAFT", "SUBMITTED", "RETURNED", "APPROVED"
    ]
    | None = None,
    scope: Literal["all", "mine"] = "all",
) -> PaginatedApiResponse[EventReportListRead]:
    response.headers["Cache-Control"] = "no-store"
    data, meta = await event_report_views_service.list_event_reports(
        session, pagination, actor.id, search, event_status, report_status, scope
    )
    return PaginatedApiResponse(
        message="Event reports retrieved successfully",
        data=data,
        meta=meta,
    )


@router.get(
    "/{event_id}/report",
    response_model=ApiResponse[EventReportRead | None],
)
async def get_event_report(
    event_id: uuid.UUID,
    response: Response,
    actor: User = Depends(require_permission("events.read")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventReportRead | None]:
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        message="Event report retrieved successfully",
        data=await event_report_views_service.read_event_report(
            session, event_id, actor.id
        ),
    )


@router.put(
    "/{event_id}/report",
    response_model=ApiResponse[EventReportRead],
)
async def save_event_report(
    event_id: uuid.UUID,
    data: EventReportInput,
    response: Response,
    actor: WorkflowActor = Depends(require_actor_permission("events.update")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventReportRead]:
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        message="Event report submitted successfully",
        data=await event_reports_service.save_event_report(
            session, event_id, data, actor
        ),
    )


@router.post("/{event_id}/report/revision", response_model=ApiResponse[EventReportRead])
async def revise_event_report(
    event_id: uuid.UUID,
    data: EventReportRevisionInput,
    response: Response,
    actor: WorkflowActor = Depends(require_actor_permission("events.update")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventReportRead]:
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        message="Report revision action saved",
        data=await event_reports_service.revise_event_report(
            session, event_id, data, actor
        ),
    )


@router.delete("/{event_id}/report", status_code=status.HTTP_204_NO_CONTENT)
async def delete_event_report_draft(
    event_id: uuid.UUID,
    actor: WorkflowActor = Depends(require_actor_permission("events.update")),
    session: AsyncSession = Depends(get_db),
) -> Response:
    await event_reports_service.delete_event_report_draft(session, event_id, actor)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{event_id}/report/export")
async def export_event_report(
    event_id: uuid.UUID,
    actor: User = Depends(require_permission("events.read")),
    session: AsyncSession = Depends(get_db),
    file_format: Literal["docx"] = Query(default="docx", alias="format"),
) -> Response:
    # Reports are exported as the Y-VIA Word template; open it in Word or
    # Google Docs to save a PDF.
    filename, content = await event_report_views_service.export_event_report(
        session, event_id, actor.id
    )
    await record_access(
        session,
        actor.id,
        "EVENT_REPORT_EXPORTED",
        "event",
        event_id,
        {"format": file_format},
    )
    media_type = (
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )
    return Response(
        content=content,
        media_type=media_type,
        headers={
            "Cache-Control": "no-store",
            "Content-Disposition": f'attachment; filename="{filename}"',
        },
    )


@router.get(
    "/{event_id}/report/attachments/{file_id}/download-url",
    response_model=ApiResponse[DownloadResponse],
)
async def get_event_report_attachment_download_url(
    event_id: uuid.UUID,
    file_id: uuid.UUID,
    response: Response,
    user: User = Depends(require_permission("events.read")),
    actor: FileActor = Depends(get_file_actor),
    files: FileService = Depends(get_file_service),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[DownloadResponse]:
    response.headers["Cache-Control"] = "no-store"
    download = await report_attachment_url(
        session, files, actor, event_id=event_id, file_id=file_id, user_id=user.id
    )
    return ApiResponse(
        message="Event report attachment download URL created successfully",
        data=download,
    )
