import uuid
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import AwareDatetime, ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.audit import service
from app.modules.audit.capture import capture
from app.modules.audit.schemas import AuditFilters, AuditLogRead
from app.modules.onboarding.services.common import (
    WorkflowActor,
    mutation,
    require_actor_permission,
)
from app.modules.permissions.services import require_permission
from app.modules.permissions.services.authorization import get_current_user
from app.modules.users.models import User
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


def filters(
    search: str | None = Query(None, max_length=255),
    action: str | None = Query(None, max_length=100),
    actor_id: uuid.UUID | None = None,
    target_id: uuid.UUID | None = None,
    outcome: Literal["succeeded", "denied", "failed", "unavailable"] | None = None,
    start: AwareDatetime | None = None,
    end: AwareDatetime | None = None,
):
    try:
        return AuditFilters(
            search=search,
            action=action,
            actor_id=actor_id,
            target_id=target_id,
            outcome=outcome,
            start=start,
            end=end,
        )
    except ValidationError:
        raise HTTPException(422, "End must be after start") from None


@router.get("", response_model=PaginatedApiResponse[AuditLogRead])
async def list_logs(
    db: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
    criteria: AuditFilters = Depends(filters),
):
    logs, meta = await service.list_logs(db, pagination, criteria)
    return {"data": logs, "meta": meta}


@router.get("/export")
async def export_logs(
    db: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
    criteria: AuditFilters = Depends(filters),
    actor: WorkflowActor = Depends(require_actor_permission("audit_logs.export")),
):
    async with mutation(db):
        logs, _ = await service.list_logs(db, pagination, criteria)
        content = service.export_csv(logs)
        await capture(
            db,
            actor_user_id=actor.user_id,
            actor_roles=actor.roles,
            action="AUDIT_LOG_EXPORTED",
            entity_type="audit_log_export",
            entity_id=uuid.UUID(int=1),
            changes={"count": len(logs)},
        )
    return Response(
        content,
        media_type="text/csv",
        headers={
            "Content-Disposition": 'attachment; filename="vmis-audit-logs.csv"',
            "Cache-Control": "no-store",
        },
    )


@router.get("/{identifier}", response_model=ApiResponse[AuditLogRead])
async def get_log(
    identifier: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    viewer: User = Depends(get_current_user),
):
    return {"data": await service.get_log(db, identifier, viewer)}
