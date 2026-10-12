import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.onboarding.schemas.audit import AuditLogRead
from app.modules.onboarding.services import audit
from app.modules.permissions.services import require_permission
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    pagination_params,
)

router = APIRouter(
    prefix="/api/v1/admin/audit-logs",
    tags=["audit logs"],
    dependencies=[Depends(require_permission("audit_logs.read"))],
)


@router.get("", response_model=PaginatedApiResponse[AuditLogRead])
async def list_logs(
    db: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
    search: str | None = Query(default=None, max_length=255),
    action: str | None = Query(default=None, min_length=1, max_length=100),
):
    logs, meta = await audit.list_logs(db, pagination, search, action)
    return {"data": logs, "meta": meta}


@router.get("/{identifier}", response_model=ApiResponse[AuditLogRead])
async def get_log(identifier: uuid.UUID, db: AsyncSession = Depends(get_db)):
    return {"data": await audit.get_log(db, identifier)}
