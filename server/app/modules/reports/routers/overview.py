import uuid
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.audit.services.capture import record_access
from app.modules.onboarding.services.common import (
    WorkflowActor,
    require_actor_permission,
)
from app.modules.reports.repositories import overview as repo
from app.modules.reports.routers.common import private
from app.modules.reports.schemas.report import (
    PdfExportInput,
    ReportFilters,
    ReportsOverview,
)
from app.modules.reports.services.report_exports import overview_workbook
from app.modules.reports.services.scope import report_scope
from app.modules.reports.services.system_reports import get_system_report
from app.shared import ApiResponse

router = APIRouter(prefix="/api/v1/admin/reports", tags=["administrator-reports"])


@router.get("/overview", response_model=ApiResponse[ReportsOverview])
async def get_overview(
    response: Response,
    period: Literal["daily", "weekly", "monthly", "yearly"] = "monthly",
    date_from: date | None = None,
    date_to: date | None = None,
    organization_id: uuid.UUID | None = None,
    dzongkhag_id: uuid.UUID | None = None,
    event_type_id: uuid.UUID | None = None,
    event_status: str | None = Query(default=None, max_length=30),
    gender: Literal["MALE", "FEMALE", "OTHER", "PREFER_NOT_TO_SAY"] | None = None,
    volunteer_status: Literal["PENDING", "ACTIVE", "SUSPENDED", "DEACTIVATED"]
    | None = None,
    organization_type_id: uuid.UUID | None = None,
    report_status: Literal["DRAFT", "SUBMITTED", "RETURNED", "APPROVED"] | None = None,
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    scope = report_scope(actor)
    filters = ReportFilters(
        period=period,
        date_from=date_from,
        date_to=date_to,
        organization_id=organization_id,
        dzongkhag_id=dzongkhag_id,
        event_type_id=event_type_id,
        event_status=event_status,
        gender=gender,
        volunteer_status=volunteer_status,
        organization_type_id=organization_type_id,
        report_status=report_status,
    )
    if date_from and date_to and date_from > date_to:
        raise HTTPException(422, "date_from must not be after date_to")
    return ApiResponse(data=await repo.overview(db, filters, scope))


@router.post("/pdf-exports", status_code=204)
async def record_pdf_export(
    data: PdfExportInput,
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    """Record a report PDF before the browser creates it."""
    if data.report_id is not None:
        await get_system_report(db, actor, data.report_id)
    await record_access(
        db,
        actor.user_id,
        "REPORT_EXPORT_ISSUED",
        "report_export" if data.report_id is None else "system_report",
        data.report_id or uuid.UUID(int=1),
        {"format": "pdf", "kind": data.kind},
    )


@router.get("/overview/export.xlsx")
async def export_overview_workbook(
    response: Response,
    period: Literal["daily", "weekly", "monthly", "yearly"] = "monthly",
    date_from: date | None = None,
    date_to: date | None = None,
    organization_id: uuid.UUID | None = None,
    dzongkhag_id: uuid.UUID | None = None,
    event_type_id: uuid.UUID | None = None,
    gender: Literal["MALE", "FEMALE", "OTHER", "PREFER_NOT_TO_SAY"] | None = None,
    volunteer_status: Literal["PENDING", "ACTIVE", "SUSPENDED", "DEACTIVATED"]
    | None = None,
    organization_type_id: uuid.UUID | None = None,
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    if date_from and date_to and date_from > date_to:
        raise HTTPException(422, "date_from must not be after date_to")
    report = await repo.overview(
        db,
        ReportFilters(
            period=period,
            date_from=date_from,
            date_to=date_to,
            organization_id=organization_id,
            dzongkhag_id=dzongkhag_id,
            event_type_id=event_type_id,
            gender=gender,
            volunteer_status=volunteer_status,
            organization_type_id=organization_type_id,
        ),
        report_scope(actor),
    )
    output = overview_workbook(report, report_scope(actor).role, date_from, date_to)
    response.headers["Cache-Control"] = "private, no-store"
    response = StreamingResponse(
        output,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": 'attachment; filename="vmis-reports-overview.xlsx"'
        },
    )
    await record_access(
        db,
        actor.user_id,
        "REPORT_EXPORT_ISSUED",
        "report_export",
        uuid.UUID(int=1),
        {"format": "xlsx", "kind": "overview"},
    )
    return response
