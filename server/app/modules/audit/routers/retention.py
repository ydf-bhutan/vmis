from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.audit.models import AuditRetentionSettings
from app.modules.audit.schemas.audit_log import (
    IngestionStatus,
    RetentionOptions,
    RetentionPreview,
    RetentionRead,
    RetentionUpdate,
)
from app.modules.audit.services import ingestion, retention
from app.modules.onboarding.services.common import (
    WorkflowActor,
    require_actor_permission,
)
from app.shared import ApiResponse

router = APIRouter(
    prefix="/api/v1/admin/audit-log-settings", tags=["Audit log settings"]
)
manager = Depends(require_actor_permission("audit_logs.retention.manage"))


@router.get("/ingestion", response_model=ApiResponse[IngestionStatus])
async def ingestion_status(
    _actor: WorkflowActor = manager, db: AsyncSession = Depends(get_db)
):
    return {"data": await ingestion.status(db)}


@router.get("", response_model=ApiResponse[RetentionRead])
async def read_settings(
    _actor: WorkflowActor = manager, db: AsyncSession = Depends(get_db)
):
    return {
        "data": await retention.settings(db, await db.get(AuditRetentionSettings, 1))
    }


@router.post("/preview", response_model=ApiResponse[RetentionPreview])
async def preview(
    data: RetentionOptions,
    _actor: WorkflowActor = manager,
    db: AsyncSession = Depends(get_db),
):
    return {"data": await retention.preview(db, data)}


@router.put("", response_model=ApiResponse[RetentionRead])
async def save_settings(
    data: RetentionUpdate,
    actor: WorkflowActor = manager,
    db: AsyncSession = Depends(get_db),
):
    return {"data": await retention.save(db, actor, data)}
