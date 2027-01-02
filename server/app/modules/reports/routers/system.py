import io
import uuid
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.audit.services.capture import record_access
from app.modules.onboarding.services.common import (
    WorkflowActor,
    require_actor_permission,
)
from app.modules.reports.routers.common import private
from app.modules.reports.schemas.report import (
    SystemReportInput,
    SystemReportListItem,
    SystemReportRead,
)
from app.modules.reports.services.system_report_exports import (
    system_report_docx,
    system_report_workbook,
)
from app.modules.reports.services.system_reports import (
    delete_system_report,
    get_system_report,
    list_system_reports,
    save_system_report,
)
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    pagination_params,
)

router = APIRouter(prefix="/api/v1/admin/reports", tags=["administrator-reports"])


@router.get("/system", response_model=PaginatedApiResponse[SystemReportListItem])
async def list_system_report_records(
    response: Response,
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
    search: str | None = Query(default=None, max_length=200),
    date_from: date | None = None,
    date_to: date | None = None,
):
    private(response)
    if date_from and date_to and date_from > date_to:
        raise HTTPException(422, "date_from must not be after date_to")
    data, meta = await list_system_reports(
        db, actor, pagination, search, date_from, date_to
    )
    return PaginatedApiResponse(
        message="System reports retrieved", data=data, meta=meta
    )


@router.post("/system", response_model=ApiResponse[SystemReportRead])
async def create_system_report_record(
    data: SystemReportInput,
    response: Response,
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    saved = await save_system_report(db, actor, data)
    return ApiResponse(message="System report generated and saved", data=saved)


@router.get("/system/{report_id}", response_model=ApiResponse[SystemReportRead])
async def read_system_report_record(
    report_id: uuid.UUID,
    response: Response,
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    return ApiResponse(data=await get_system_report(db, actor, report_id))


@router.put("/system/{report_id}", response_model=ApiResponse[SystemReportRead])
async def update_system_report_record(
    report_id: uuid.UUID,
    data: SystemReportInput,
    response: Response,
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    saved = await save_system_report(db, actor, data, report_id)
    return ApiResponse(message="System report updated", data=saved)


@router.delete("/system/{report_id}", status_code=204)
async def remove_system_report_record(
    report_id: uuid.UUID,
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    await delete_system_report(db, actor, report_id)


@router.get("/system/{report_id}/export.xlsx")
async def export_system_report_workbook(
    report_id: uuid.UUID,
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    report = await get_system_report(db, actor, report_id)
    output = system_report_workbook(report)
    response = StreamingResponse(
        output,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Cache-Control": "no-store",
            "Content-Disposition": f'attachment; filename="vmis-system-report-{report_id}.xlsx"',
        },
    )
    await record_access(
        db,
        actor.user_id,
        "REPORT_EXPORT_ISSUED",
        "system_report",
        report_id,
        {"format": "xlsx", "kind": "system"},
    )
    return response


@router.get("/system/{report_id}/export.docx")
async def export_system_report_docx(
    report_id: uuid.UUID,
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    report = await get_system_report(db, actor, report_id)

    response = StreamingResponse(
        io.BytesIO(system_report_docx(report)),
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={
            "Cache-Control": "no-store",
            "Content-Disposition": f'attachment; filename="vmis-system-report-{report_id}.docx"',
        },
    )
    await record_access(
        db,
        actor.user_id,
        "REPORT_EXPORT_ISSUED",
        "system_report",
        report_id,
        {"format": "docx", "kind": "system"},
    )
    return response
