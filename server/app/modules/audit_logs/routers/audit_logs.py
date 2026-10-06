import csv
import io
import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.audit_logs.schemas import AuditLogRead
from app.modules.audit_logs.services import (
    get_audit_log,
    get_audit_logs,
    get_audit_logs_for_export,
)
from app.modules.permissions.services.authorization import require_permission
from app.modules.users.models import User
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    pagination_params,
)


router = APIRouter(
    prefix="/api/v1/audit-logs",
    tags=["audit-logs"],
)


def build_audit_log_response(log) -> AuditLogRead:
    actor_name = None

    if log.actor and log.actor.profile:
        actor_name = (
            f"{log.actor.profile.first_name} "
            f"{log.actor.profile.last_name}"
        ).strip()

    return AuditLogRead(
        id=log.id,
        actor_user_id=log.actor_user_id,
        actor_name=actor_name,
        action=log.action,
        module=log.module,
        target_type=log.target_type,
        target_id=log.target_id,
        status=log.status,
        before_data=log.before_data,
        after_data=log.after_data,
        metadata=log.metadata_json,
        occurred_at=log.occurred_at,
    )


@router.get(
    "",
    response_model=PaginatedApiResponse[AuditLogRead],
)
async def list_logs(
    search: str | None = Query(default=None),
    actor_user_id: uuid.UUID | None = Query(default=None),
    action: str | None = Query(default=None),
    module: str | None = Query(default=None),
    status_filter: str | None = Query(
        default=None,
        alias="status",
    ),
    date_from: datetime | None = Query(default=None),
    date_to: datetime | None = Query(default=None),
    _: User = Depends(
        require_permission("audit_logs.read")
    ),
    session: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(
        pagination_params
    ),
) -> PaginatedApiResponse[AuditLogRead]:

    logs, meta = await get_audit_logs(
        session,
        pagination,
        search=search,
        actor_user_id=actor_user_id,
        action=action,
        module=module,
        status=status_filter,
        date_from=date_from,
        date_to=date_to,
    )

    return PaginatedApiResponse[AuditLogRead](
        message="Audit logs retrieved successfully",
        data=[
            build_audit_log_response(log)
            for log in logs
        ],
        meta=meta,
    )


@router.get("/export")
async def export_logs(
    search: str | None = Query(default=None),
    actor_user_id: uuid.UUID | None = Query(default=None),
    action: str | None = Query(default=None),
    module: str | None = Query(default=None),
    status_filter: str | None = Query(
        default=None,
        alias="status",
    ),
    date_from: datetime | None = Query(default=None),
    date_to: datetime | None = Query(default=None),
    _: User = Depends(
        require_permission("audit_logs.read")
    ),
    session: AsyncSession = Depends(get_db),
) -> Response:

    logs = await get_audit_logs_for_export(
        session,
        search=search,
        actor_user_id=actor_user_id,
        action=action,
        module=module,
        status=status_filter,
        date_from=date_from,
        date_to=date_to,
    )

    output = io.StringIO()

    writer = csv.writer(output)

    writer.writerow(
        [
            "Timestamp",
            "User",
            "Action",
            "Module",
            "Affected Record",
            "Status",
        ]
    )

    for log in logs:
        actor_name = ""

        if log.actor and log.actor.profile:
            actor_name = (
                f"{log.actor.profile.first_name} "
                f"{log.actor.profile.last_name}"
            ).strip()

        affected_record = (
            f"{log.target_type or ''}: "
            f"{log.target_id or ''}"
        ).strip(": ")

        writer.writerow(
            [
                log.occurred_at.isoformat(),
                actor_name,
                log.action,
                log.module,
                affected_record,
                log.status,
            ]
        )

    return Response(
        content=output.getvalue(),
        media_type="text/csv",
        headers={
            "Content-Disposition":
                'attachment; filename="audit-logs.csv"'
        },
    )


@router.get(
    "/{audit_log_id}",
    response_model=ApiResponse[AuditLogRead],
)
async def view_log(
    audit_log_id: uuid.UUID,
    _: User = Depends(
        require_permission("audit_logs.read")
    ),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[AuditLogRead]:

    log = await get_audit_log(
        session,
        audit_log_id,
    )

    if log is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Audit log not found",
        )

    return ApiResponse[AuditLogRead](
        message="Audit log retrieved successfully",
        data=build_audit_log_response(log),
    )