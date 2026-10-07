import uuid
from datetime import datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit_logs.models import AuditLog
from app.modules.audit_logs.repositories import (
    get_audit_log_by_id,
    list_audit_logs,
    list_audit_logs_for_export,
)
from app.shared import PaginationMeta, PaginationParams


async def record_audit_log(
    session: AsyncSession,
    *,
    actor_user_id: uuid.UUID | None,
    action: str,
    module: str,
    target_type: str | None = None,
    target_id: str | None = None,
    status: str = "SUCCESS",
    before_data: dict[str, Any] | None = None,
    after_data: dict[str, Any] | None = None,
    metadata: dict[str, Any] | None = None,
) -> AuditLog:

    audit_log = AuditLog(
        actor_user_id=actor_user_id,
        action=action,
        module=module,
        target_type=target_type,
        target_id=target_id,
        status=status,
        before_data=before_data,
        after_data=after_data,
        metadata_json=metadata,
    )

    session.add(audit_log)

    await session.flush()

    return audit_log


async def get_audit_logs(
    session: AsyncSession,
    pagination: PaginationParams,
    *,
    search: str | None = None,
    actor_user_id: uuid.UUID | None = None,
    action: str | None = None,
    module: str | None = None,
    status: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
) -> tuple[list[AuditLog], PaginationMeta]:

    return await list_audit_logs(
        session,
        pagination,
        search=search,
        actor_user_id=actor_user_id,
        action=action,
        module=module,
        status=status,
        date_from=date_from,
        date_to=date_to,
    )


async def get_audit_log(
    session: AsyncSession,
    audit_log_id: uuid.UUID,
) -> AuditLog | None:

    return await get_audit_log_by_id(
        session,
        audit_log_id,
    )


async def get_audit_logs_for_export(
    session: AsyncSession,
    *,
    search: str | None = None,
    actor_user_id: uuid.UUID | None = None,
    action: str | None = None,
    module: str | None = None,
    status: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
) -> list[AuditLog]:

    return await list_audit_logs_for_export(
        session,
        search=search,
        actor_user_id=actor_user_id,
        action=action,
        module=module,
        status=status,
        date_from=date_from,
        date_to=date_to,
    )
