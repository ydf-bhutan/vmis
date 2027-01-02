import asyncio
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.session import get_db
from app.modules.audit.services.capture import record_access
from app.modules.onboarding.services.common import (
    WorkflowActor,
    require_actor_permission,
)
from app.modules.reports.routers.common import private
from app.modules.reports.schemas.upshift import (
    MonthKey,
    SessionEvidence,
    SessionEvidenceRequest,
    UpshiftInput,
    UpshiftReport,
)
from app.modules.reports.services.upshift import (
    read_upshift,
    save_upshift,
    session_evidence,
)
from app.modules.reports.services.upshift_exports import monthly_pptx, progress_docx
from app.shared import ApiResponse

router = APIRouter(prefix="/api/v1/admin/reports", tags=["administrator-reports"])


@router.get("/upshift-month", response_model=ApiResponse[UpshiftReport])
async def get_upshift_month(
    response: Response,
    key: Annotated[MonthKey, Query()],
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    return ApiResponse(data=await read_upshift(db, actor, key))


@router.put("/upshift-month", response_model=ApiResponse[UpshiftReport])
async def put_upshift_month(
    data: UpshiftInput,
    response: Response,
    key: Annotated[MonthKey, Query()],
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    return ApiResponse(data=await save_upshift(db, actor, key, data))


@router.post(
    "/upshift-month/session-evidence", response_model=ApiResponse[SessionEvidence]
)
async def get_upshift_session_evidence(
    data: SessionEvidenceRequest,
    response: Response,
    key: Annotated[MonthKey, Query()],
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    return ApiResponse(data=await session_evidence(db, actor, key, data))


@router.get("/upshift-month/export.{form}")
async def export_upshift_month(
    form: Literal["docx", "pptx"],
    key: Annotated[MonthKey, Query()],
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    report = await read_upshift(db, actor, key)
    if not report.version or report._source_id is None:
        raise HTTPException(404, "Save the report before exporting.")
    if form == "docx":
        content = await asyncio.to_thread(
            progress_docx, key, report, get_settings().frontend_url
        )
        mime = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    else:
        content = await asyncio.to_thread(monthly_pptx, key, report)
        mime = (
            "application/vnd.openxmlformats-officedocument.presentationml.presentation"
        )
    response = Response(
        content,
        media_type=mime,
        headers={
            "Content-Disposition": f'attachment; filename="upshift-{key.month:%Y-%m}.{form}"'
        },
    )
    private(response)
    await record_access(
        db,
        actor.user_id,
        "REPORT_EXPORT_ISSUED",
        "upshift_monthly_report",
        report._source_id,
        {"format": form, "kind": "upshift"},
    )
    return response
