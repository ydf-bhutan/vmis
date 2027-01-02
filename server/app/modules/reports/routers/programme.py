from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.files.routers.dependencies import get_file_service
from app.modules.files.schemas.file import DownloadResponse
from app.modules.files.services import FileService
from app.modules.onboarding.services.common import (
    WorkflowActor,
    mutation,
    require_actor_permission,
    require_any_actor_permission,
)
from app.modules.reports.schemas.programme import (
    ProgrammeAnalytics,
    ProgrammeAnalyticsQuery,
    ProgrammeReportCreate,
    ProgrammeReportRead,
    ReportKind,
    ReportSubmissionOptions,
    RoutingUpdate,
)
from app.modules.reports.schemas.upshift import (
    MonthKey,
    ProgrammeSessionEvidence,
    SessionEvidenceRequest,
)
from app.modules.reports.schemas.yvia_period import PeriodEvidence, PeriodKey
from app.modules.reports.services import programme as service
from app.modules.reports.services import programme_analytics
from app.modules.reports.services.upshift import session_evidence
from app.modules.reports.services.yvia_evidence import read_period_evidence
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    pagination_params,
)


def private_response(response: Response) -> None:
    response.headers["Cache-Control"] = "private, no-store"


router = APIRouter(
    prefix="/api/v1/programme-reports",
    tags=["programme-reports"],
    dependencies=[Depends(private_response)],
)

View = Literal["mine", "district", "admin"]
read_access = require_any_actor_permission(
    "reports.submit_cluster",
    "reports.submit_district",
    "reports.receive_district",
    "reports.receive_all",
)
submit_access = require_any_actor_permission(
    "reports.submit_cluster", "reports.submit_district"
)
settings_access = require_actor_permission("reports.configure_routing")


@router.get("/analytics", response_model=ApiResponse[ProgrammeAnalytics])
async def get_analytics(
    query: Annotated[ProgrammeAnalyticsQuery, Query()],
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    pagination = PaginationParams(page=query.page, page_size=12)
    return {"data": await programme_analytics.overview(db, actor, query, pagination)}


@router.get("/evidence", response_model=ApiResponse[PeriodEvidence])
async def get_evidence(
    key: Annotated[PeriodKey, Query()],
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    return {"data": await read_period_evidence(db, actor, key)}


@router.post("/session-evidence", response_model=ApiResponse[ProgrammeSessionEvidence])
async def get_programme_sessions(
    data: SessionEvidenceRequest,
    key: Annotated[MonthKey, Query()],
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    return {"data": await session_evidence(db, actor, key, data, programme_detail=True)}


@router.get("/routing", response_model=ApiResponse[RoutingUpdate])
async def get_routing(
    actor: WorkflowActor = Depends(settings_access), db: AsyncSession = Depends(get_db)
):
    actor.require_role("ADMIN")
    row = await service.routing(db)
    return {"data": {"mode": row.mode, "version": row.version}}


@router.put("/routing", response_model=ApiResponse[RoutingUpdate])
async def set_routing(
    data: RoutingUpdate,
    actor: WorkflowActor = Depends(settings_access),
    db: AsyncSession = Depends(get_db),
):
    return {"data": await service.update_routing(db, actor, data)}


@router.get("/options", response_model=ApiResponse[ReportSubmissionOptions])
async def get_options(
    actor: WorkflowActor = Depends(submit_access), db: AsyncSession = Depends(get_db)
):
    return {"data": await service.options(db, actor)}


@router.get("", response_model=PaginatedApiResponse[ProgrammeReportRead])
async def list_reports(
    view: View,
    search: str | None = Query(default=None, max_length=200),
    kind: ReportKind | None = None,
    pagination: PaginationParams = Depends(pagination_params),
    actor: WorkflowActor = Depends(read_access),
    db: AsyncSession = Depends(get_db),
):
    return await service.list_reports(
        db, actor, view, pagination, search=search, kind=kind
    )


@router.post("", status_code=201, response_model=ApiResponse[ProgrammeReportRead])
async def submit_report(
    data: ProgrammeReportCreate,
    actor: WorkflowActor = Depends(submit_access),
    db: AsyncSession = Depends(get_db),
    files: FileService = Depends(get_file_service),
):
    return {"data": await service.submit(db, actor, data, files)}


@router.get("/{report_id}/download", response_model=ApiResponse[DownloadResponse])
async def get_pdf(
    report_id: UUID,
    view: View,
    preview: bool = False,
    actor: WorkflowActor = Depends(read_access),
    db: AsyncSession = Depends(get_db),
    files: FileService = Depends(get_file_service),
):
    return {
        "data": await service.download(
            db, actor, report_id, view, files, preview=preview
        )
    }


@router.post("/{report_id}/forward", status_code=204)
async def forward(
    report_id: UUID,
    actor: WorkflowActor = Depends(require_actor_permission("reports.forward")),
    db: AsyncSession = Depends(get_db),
):
    async with mutation(db):
        row = await service.waiting_report(db, actor, report_id)
        await service.forward_report(db, actor, row)
