import uuid
from datetime import UTC, date, datetime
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
from app.modules.reports.repositories import report_rows as repo
from app.modules.reports.routers.common import private
from app.modules.reports.schemas.report import (
    ReportFilters,
    ReportTransitionInput,
    ReportTransitionRead,
)
from app.modules.reports.schemas.report_kinds import ReportKind
from app.modules.reports.services.report_exports import (
    report_rows_csv,
    report_rows_docx,
    report_rows_workbook,
)
from app.modules.reports.services.scope import report_scope
from app.modules.reports.services.workflow import transition_report
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    pagination_params,
)

router = APIRouter(prefix="/api/v1/admin/reports", tags=["administrator-reports"])


@router.get("/{kind}", response_model=PaginatedApiResponse)
async def list_report_rows(
    kind: ReportKind,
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
    search: str | None = Query(default=None, max_length=200),
    sort_order: Literal["asc", "desc"] = "desc",
    pagination: PaginationParams = Depends(pagination_params),
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    scope = report_scope(actor, kind)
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
    rows, meta = await repo.rows(
        db,
        kind,
        pagination,
        filters=filters,
        search=search,
        sort_order=sort_order,
        scope=scope,
    )
    return PaginatedApiResponse(
        data=rows, meta=meta, message=f"{kind.title()} report retrieved"
    )


@router.post(
    "/{report_id}/transition", response_model=ApiResponse[ReportTransitionRead]
)
async def change_report_status(
    report_id: uuid.UUID,
    data: ReportTransitionInput,
    response: Response,
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    scope = report_scope(actor)
    report = await transition_report(
        db,
        report_id,
        data.action,
        data.comment,
        actor,
        scope,
        submitted_at=data.submitted_at,
    )
    return ApiResponse(
        message="Report workflow updated",
        data=ReportTransitionRead(
            id=report.id, status=report.status, workflow_stage=report.workflow_stage
        ),
    )


@router.get("/export/{kind}.csv")
async def export_report_rows(
    kind: ReportKind,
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
    search: str | None = Query(default=None, max_length=200),
    sort_order: Literal["asc", "desc"] = "desc",
    output: Literal["csv", "pdf"] = "csv",
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    scope = report_scope(actor, kind)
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

    stamp = datetime.now(UTC).date().isoformat()
    response = StreamingResponse(
        report_rows_csv(
            db, kind, filters, search=search, sort_order=sort_order, scope=scope
        ),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="vmis-{kind}-report-{stamp}.csv"',
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )
    await record_access(
        db,
        actor.user_id,
        "REPORT_EXPORT_ISSUED",
        "report_export",
        uuid.UUID(int=1),
        {"format": output, "kind": kind},
    )
    return response


@router.get("/export/{kind}.xlsx")
async def export_report_workbook(
    kind: ReportKind,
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
    search: str | None = Query(default=None, max_length=200),
    sort_order: Literal["asc", "desc"] = "desc",
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    scope = report_scope(actor, kind)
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

    content = await report_rows_workbook(
        db, kind, filters, search=search, sort_order=sort_order, scope=scope
    )
    stamp = datetime.now(UTC).date().isoformat()
    response = Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": (
                f'attachment; filename="vmis-{kind}-report-{stamp}.xlsx"'
            ),
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )
    await record_access(
        db,
        actor.user_id,
        "REPORT_EXPORT_ISSUED",
        "report_export",
        uuid.UUID(int=1),
        {"format": "xlsx", "kind": kind},
    )
    return response


@router.get("/export/{kind}.docx")
async def export_report_docx(
    kind: ReportKind,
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
    search: str | None = Query(default=None, max_length=200),
    sort_order: Literal["asc", "desc"] = "desc",
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    scope = report_scope(actor, kind)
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
    content = await report_rows_docx(
        db, kind, filters, search=search, sort_order=sort_order, scope=scope
    )
    stamp = datetime.now(UTC).date().isoformat()
    response = Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={
            "Content-Disposition": f'attachment; filename="vmis-{kind}-report-{stamp}.docx"',
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )
    await record_access(
        db,
        actor.user_id,
        "REPORT_EXPORT_ISSUED",
        "report_export",
        uuid.UUID(int=1),
        {"format": "docx", "kind": kind},
    )
    return response
