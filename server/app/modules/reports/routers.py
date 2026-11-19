import csv
import io
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, date, datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.onboarding.services.common import (
    WorkflowActor,
    require_actor_permission,
)
from app.modules.reports import repositories as repo
from app.modules.reports.repositories import ReportScope
from app.modules.reports.schemas import (
    ReportFilters,
    ReportsOverview,
    ReportTransitionInput,
    ReportTransitionRead,
)
from app.modules.reports.services import transition_report
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    pagination_params,
)

router = APIRouter(prefix="/api/v1/admin/reports", tags=["administrator-reports"])

ReportKind = Literal[
    "volunteers",
    "events",
    "clusters",
    "dzongkhags",
    "submissions",
    "consolidated",
    "mine",
]

ROLE_KINDS = {
    "ADMIN": {
        "volunteers",
        "events",
        "clusters",
        "dzongkhags",
        "submissions",
        "consolidated",
    },
    "DZONGKHAG_COORDINATOR": {
        "events",
        "clusters",
        "submissions",
        "consolidated",
    },
    "CLUSTER_COORDINATOR": {"events", "mine"},
}


def report_scope(actor: WorkflowActor, kind: str | None = None) -> ReportScope:
    role: Literal["ADMIN", "DZONGKHAG_COORDINATOR", "CLUSTER_COORDINATOR"]
    if "ADMIN" in actor.roles:
        role = "ADMIN"
    elif "DZONGKHAG_COORDINATOR" in actor.roles:
        role = "DZONGKHAG_COORDINATOR"
    elif "CLUSTER_COORDINATOR" in actor.roles:
        role = "CLUSTER_COORDINATOR"
    else:
        raise HTTPException(403, "An active reporting role is required")
    if kind is not None and kind not in ROLE_KINDS[role]:
        raise HTTPException(403, "Report access is outside your assigned role")
    return ReportScope(user_id=actor.user_id, role=role)


def private(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"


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
    )
    if date_from and date_to and date_from > date_to:
        raise HTTPException(422, "date_from must not be after date_to")
    return ApiResponse(data=await repo.overview(db, filters, scope))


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
    )
    if date_from and date_to and date_from > date_to:
        raise HTTPException(422, "date_from must not be after date_to")

    async def content() -> AsyncIterator[str]:
        page = 1
        columns: list[str] | None = None
        while True:
            batch, meta = await repo.rows(
                db,
                kind,
                PaginationParams(page=page, page_size=100),
                filters=filters,
                search=search,
                sort_order=sort_order,
                scope=scope,
            )
            if columns is None:
                columns = list(batch[0].values) if batch else []
                buffer = io.StringIO()
                csv.writer(buffer).writerow(
                    ["id", "name", "context", "status", *columns]
                )
                yield buffer.getvalue()
            for row in batch:
                buffer = io.StringIO()
                csv.writer(buffer).writerow(
                    [
                        str(row.id),
                        row.primary,
                        row.secondary or "",
                        row.status or "",
                        *(row.values.get(column) for column in columns),
                    ]
                )
                yield buffer.getvalue()
            if not meta.has_next:
                break
            page += 1

    stamp = datetime.now(UTC).date().isoformat()
    return StreamingResponse(
        content(),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="vmis-{kind}-report-{stamp}.csv"',
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )
