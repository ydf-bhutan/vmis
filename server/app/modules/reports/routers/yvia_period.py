import asyncio
import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.session import get_db
from app.modules.audit.services.capture import record_access
from app.modules.files.routers.dependencies import get_file_service
from app.modules.files.schemas.file import DownloadResponse
from app.modules.files.services import FileService
from app.modules.onboarding.services.common import (
    WorkflowActor,
    require_actor_permission,
)
from app.modules.permissions.services.authorization import bearer
from app.modules.reports.routers.common import private
from app.modules.reports.schemas.vimo import DraftOverview
from app.modules.reports.schemas.yvia_period import (
    PeriodListItem,
    PeriodReport,
    PeriodReportQuery,
    PeriodSave,
    SavedPeriodReportQuery,
)
from app.modules.reports.services.vimo import draft_overview
from app.modules.reports.services.yvia_export import build_period_docx
from app.modules.reports.services.yvia_period import (
    delete_period,
    download_attachment,
    list_periods,
    read_period,
    save_period,
)
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    pagination_params,
)

router = APIRouter(prefix="/api/v1/admin/reports", tags=["administrator-reports"])


@router.get("/yvia-period/list", response_model=PaginatedApiResponse[PeriodListItem])
async def list_yvia_periods(
    response: Response,
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
):
    private(response)
    rows, meta = await list_periods(db, actor, pagination)
    return PaginatedApiResponse(data=rows, meta=meta)


@router.get("/yvia-period", response_model=ApiResponse[PeriodReport])
async def get_yvia_period(
    response: Response,
    query: Annotated[PeriodReportQuery, Query()],
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    return ApiResponse(data=await read_period(db, actor, query.period, query.report_id))


@router.put("/yvia-period", response_model=ApiResponse[PeriodReport])
async def put_yvia_period(
    data: PeriodSave,
    response: Response,
    query: Annotated[PeriodReportQuery, Query()],
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
    files: FileService = Depends(get_file_service),
):
    private(response)
    return ApiResponse(
        data=await save_period(db, actor, query.period, data, files, query.report_id)
    )


@router.get(
    "/yvia-period/attachment/download-url",
    response_model=ApiResponse[DownloadResponse],
)
async def get_yvia_period_attachment(
    response: Response,
    query: Annotated[SavedPeriodReportQuery, Query()],
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
    files: FileService = Depends(get_file_service),
):
    private(response)
    return ApiResponse(
        data=await download_attachment(db, actor, query.period, query.report_id, files)
    )


@router.delete("/yvia-period")
async def remove_yvia_period(
    response: Response,
    query: Annotated[SavedPeriodReportQuery, Query()],
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    await delete_period(db, actor, query.period, query.report_id)
    return ApiResponse(message="Draft report deleted", data={"deleted": True})


@router.post("/yvia-period/draft-overview", response_model=ApiResponse[DraftOverview])
async def draft_yvia_overview(
    request: Request,
    response: Response,
    query: Annotated[PeriodReportQuery, Query()],
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    request_id: Annotated[uuid.UUID | None, Header(alias="Idempotency-Key")] = None,
):
    private(response)
    return ApiResponse(
        data=await draft_overview(
            db,
            actor,
            query.period,
            query.report_id,
            get_settings(),
            request.app.state.assistant_runtime,
            credentials,
            request_id,
        )
    )


@router.get("/yvia-period/export.{form}")
async def export_yvia_period(
    form: Literal["docx"],
    query: Annotated[PeriodReportQuery, Query()],
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    key = query.period
    report = await read_period(db, actor, key, query.report_id)
    if not report.version or report.report_id is None:
        raise HTTPException(404, "Save the period report before exporting.")
    content = await asyncio.to_thread(
        build_period_docx, key, report, get_settings().frontend_url
    )
    mime = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    response = Response(
        content,
        media_type=mime,
        headers={
            "Content-Disposition": f'attachment; filename="yvia-{key.date_from}-{key.date_to}-{report.report_id}.{form}"'
        },
    )
    private(response)
    await record_access(
        db,
        actor.user_id,
        "REPORT_EXPORT_ISSUED",
        "yvia_period_report",
        report.report_id,
        {"format": "docx", "kind": "yvia"},
    )
    return response
