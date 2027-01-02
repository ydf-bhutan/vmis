import asyncio
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.session import get_db
from app.modules.audit.services.capture import record_access
from app.modules.onboarding.services.common import (
    WorkflowActor,
    require_actor_permission,
)
from app.modules.reports.routers.common import private
from app.modules.reports.schemas.annual_work_plan import PlanInput, PlanView
from app.modules.reports.services.annual_work_plan import (
    build_plan_workbook,
    read_plan,
    save_plan,
)
from app.shared import ApiResponse

router = APIRouter(prefix="/api/v1/admin/reports", tags=["administrator-reports"])


PlanYear = Annotated[int, Path(ge=2000, le=2100)]


@router.get("/annual-work-plan/{year}", response_model=ApiResponse[PlanView])
async def get_annual_work_plan(
    year: PlanYear,
    response: Response,
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    return ApiResponse(data=await read_plan(db, actor, year))


@router.put("/annual-work-plan/{year}", response_model=ApiResponse[PlanView])
async def put_annual_work_plan(
    year: PlanYear,
    data: PlanInput,
    response: Response,
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    return ApiResponse(data=await save_plan(db, actor, year, data))


@router.get("/annual-work-plan/{year}/export.xlsx")
async def export_annual_work_plan(
    year: PlanYear,
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    plan = await read_plan(db, actor, year)
    if not plan.version or plan._source_id is None:
        raise HTTPException(404, "Save the work plan before exporting.")
    content = await asyncio.to_thread(
        build_plan_workbook, year, plan, get_settings().frontend_url
    )
    response = Response(
        content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="awp-yvia-{year}.xlsx"'},
    )
    private(response)
    await record_access(
        db,
        actor.user_id,
        "REPORT_EXPORT_ISSUED",
        "annual_work_plan",
        plan._source_id,
        {"format": "xlsx", "kind": "annual"},
    )
    return response
