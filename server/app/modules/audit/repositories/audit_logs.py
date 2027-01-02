"""Audit query predicates and bounded paging."""

import uuid
from collections.abc import AsyncGenerator, Sequence

from sqlalchemy import Select, String, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.models import AuditLog
from app.modules.audit.schemas.audit_log import AuditFilters
from app.shared import PaginationParams, paginate_statement


def matching_logs(filters: AuditFilters) -> Select[tuple[AuditLog]]:
    """Select the filtered history, newest first."""
    statement = select(AuditLog)
    if filters.search and (pattern := filters.search.strip().lower()):
        fields = [
            AuditLog.action,
            AuditLog.entity_type,
            AuditLog.entity_id.cast(String),
            AuditLog.actor_user_id.cast(String),
            AuditLog.actor_snapshot["name"].as_string(),
            AuditLog.actor_snapshot["email"].as_string(),
            AuditLog.target_snapshot["name"].as_string(),
            AuditLog.target_snapshot["email"].as_string(),
            AuditLog.reason_code,
        ]
        statement = statement.where(
            or_(
                *(
                    func.lower(field).contains(pattern, autoescape=True)
                    for field in fields
                )
            )
        )
    if filters.action:
        statement = statement.where(AuditLog.action == filters.action)
    if filters.actor_id:
        statement = statement.where(AuditLog.actor_user_id == filters.actor_id)
    if filters.target_id:
        statement = statement.where(AuditLog.entity_id == filters.target_id)
    if filters.outcome:
        outcome = None if filters.outcome == "unavailable" else filters.outcome
        statement = statement.where(AuditLog.outcome == outcome)
    if filters.start:
        statement = statement.where(AuditLog.created_at >= filters.start)
    if filters.end:
        statement = statement.where(AuditLog.created_at < filters.end)
    return statement.order_by(AuditLog.created_at.desc(), AuditLog.id.desc())


async def list_logs(
    db: AsyncSession, pagination: PaginationParams, filters: AuditFilters
):
    return await paginate_statement(db, matching_logs(filters), pagination)


async def stream_logs(
    db: AsyncSession, filters: AuditFilters, *, limit: int, batch_size: int
) -> AsyncGenerator[Sequence[AuditLog]]:
    """Read matching rows in batches from one database snapshot."""
    result = await db.stream_scalars(
        matching_logs(filters).limit(limit).execution_options(yield_per=batch_size)
    )
    try:
        async for batch in result.partitions():
            yield batch
    finally:
        await result.close()


async def get_log(db: AsyncSession, identifier: uuid.UUID):
    return await db.get(AuditLog, identifier)
