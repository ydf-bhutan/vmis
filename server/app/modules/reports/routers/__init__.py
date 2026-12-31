from fastapi import APIRouter

from app.modules.reports.routers.annual_work_plan import (
    router as annual_work_plan_router,
)
from app.modules.reports.routers.consolidated import router as consolidated_router
from app.modules.reports.routers.overview import router as overview_router
from app.modules.reports.routers.report_rows import router as report_rows_router
from app.modules.reports.routers.system import router as system_router
from app.modules.reports.routers.upshift import router as upshift_router
from app.modules.reports.routers.yvia_period import router as yvia_period_router

router = APIRouter()
# Fixed paths come before /{id} paths, so order matters here.
for child in (
    system_router,
    consolidated_router,
    overview_router,
    yvia_period_router,
    annual_work_plan_router,
    upshift_router,
    report_rows_router,
):
    router.include_router(child)

__all__ = ["router"]
