"""Audit query predicates and bounded paging."""

import uuid

from sqlalchemy import String, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.models import AuditLog
from app.modules.audit.schemas import AuditFilters
from app.shared import PaginationParams, paginate_statement


async def list_logs(
    db: AsyncSession, pagination: PaginationParams, filters: AuditFilters
):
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
    return await paginate_statement(
        db,
        statement.order_by(AuditLog.created_at.desc(), AuditLog.id.desc()),
        pagination,
    )


async def get_log(db: AsyncSession, identifier: uuid.UUID):
    return await db.get(AuditLog, identifier)
