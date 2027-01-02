import uuid
from datetime import date

from fastapi import APIRouter, Depends, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.onboarding.services.common import (
    WorkflowActor,
    require_actor_permission,
)
from app.modules.reports.routers.common import private
from app.modules.reports.schemas.report import (
    ConsolidatedPreview,
    ConsolidatedReportInput,
    ConsolidatedReportRead,
    ConsolidatedTransitionInput,
)
from app.modules.reports.services.consolidation import (
    delete_consolidated_report,
    preview_consolidated_report,
    read_consolidated_report,
    review_consolidated_report,
    save_consolidated_report,
)
from app.modules.reports.services.scope import report_scope
from app.shared import ApiResponse

router = APIRouter(prefix="/api/v1/admin/reports", tags=["administrator-reports"])


@router.get("/consolidated/preview", response_model=ApiResponse[ConsolidatedPreview])
async def preview_consolidated(
    dzongkhag_id: uuid.UUID,
    date_from: date,
    date_to: date,
    response: Response,
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    report_scope(actor, "consolidated")
    data = await preview_consolidated_report(
        db,
        actor=actor,
        dzongkhag_id=dzongkhag_id,
        date_from=date_from,
        date_to=date_to,
    )
    return ApiResponse(data=data)


@router.post("/consolidated", response_model=ApiResponse[ConsolidatedReportRead])
async def create_consolidated(
    data: ConsolidatedReportInput,
    response: Response,
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    report_scope(actor, "consolidated")
    saved = await save_consolidated_report(db, data, actor)
    return ApiResponse(message="Consolidated report saved", data=saved)


@router.get(
    "/consolidated/{report_id}", response_model=ApiResponse[ConsolidatedReportRead]
)
async def get_consolidated(
    report_id: uuid.UUID,
    response: Response,
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    report_scope(actor, "consolidated")
    return ApiResponse(data=await read_consolidated_report(db, report_id, actor))


@router.put(
    "/consolidated/{report_id}", response_model=ApiResponse[ConsolidatedReportRead]
)
async def update_consolidated(
    report_id: uuid.UUID,
    data: ConsolidatedReportInput,
    response: Response,
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    report_scope(actor, "consolidated")
    saved = await save_consolidated_report(db, data, actor, report_id)
    return ApiResponse(message="Consolidated report saved", data=saved)


@router.post(
    "/consolidated/{report_id}/transition",
    response_model=ApiResponse[ConsolidatedReportRead],
)
async def transition_consolidated(
    report_id: uuid.UUID,
    data: ConsolidatedTransitionInput,
    response: Response,
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    report_scope(actor, "consolidated")
    saved = await review_consolidated_report(
        db, report_id, data.action, data.comment, actor
    )
    return ApiResponse(message="Consolidated report workflow updated", data=saved)


@router.delete("/consolidated/{report_id}", status_code=204)
async def remove_consolidated(
    report_id: uuid.UUID,
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    report_scope(actor, "consolidated")
    await delete_consolidated_report(db, report_id, actor)
