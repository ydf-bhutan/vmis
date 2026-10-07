import uuid
from datetime import datetime

from sqlalchemy import String, cast, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.audit_logs.models import AuditLog
from app.modules.users.models import User
from app.shared import PaginationMeta, PaginationParams, paginate_statement


def apply_audit_filters(
    statement,
    *,
    search: str | None = None,
    actor_user_id: uuid.UUID | None = None,
    action: str | None = None,
    module: str | None = None,
    status: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
):
    if actor_user_id is not None:
        statement = statement.where(
            AuditLog.actor_user_id == actor_user_id
        )

    if action:
        statement = statement.where(AuditLog.action == action)

    if module:
        statement = statement.where(AuditLog.module == module)

    if status:
        statement = statement.where(AuditLog.status == status)

    if date_from:
        statement = statement.where(
            AuditLog.occurred_at >= date_from
        )

    if date_to:
        statement = statement.where(
            AuditLog.occurred_at <= date_to
        )

    if search:
        keyword = f"%{search.strip()}%"

        statement = statement.where(
            or_(
                AuditLog.action.ilike(keyword),
                AuditLog.module.ilike(keyword),
                AuditLog.target_type.ilike(keyword),
                AuditLog.target_id.ilike(keyword),
                AuditLog.status.ilike(keyword),
                cast(AuditLog.actor_user_id, String).ilike(keyword),
            )
        )

    return statement


async def list_audit_logs(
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

    statement = (
        select(AuditLog)
        .options(
            selectinload(AuditLog.actor).selectinload(User.profile)
        )
        .order_by(AuditLog.occurred_at.desc())
    )

    statement = apply_audit_filters(
        statement,
        search=search,
        actor_user_id=actor_user_id,
        action=action,
        module=module,
        status=status,
        date_from=date_from,
        date_to=date_to,
    )

    return await paginate_statement(
        session,
        statement,
        pagination,
    )


async def get_audit_log_by_id(
    session: AsyncSession,
    audit_log_id: uuid.UUID,
) -> AuditLog | None:

    statement = (
        select(AuditLog)
        .options(
            selectinload(AuditLog.actor).selectinload(User.profile)
        )
        .where(AuditLog.id == audit_log_id)
    )

    return await session.scalar(statement)


async def list_audit_logs_for_export(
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

    statement = (
        select(AuditLog)
        .options(
            selectinload(AuditLog.actor).selectinload(User.profile)
        )
        .order_by(AuditLog.occurred_at.desc())
    )

    statement = apply_audit_filters(
        statement,
        search=search,
        actor_user_id=actor_user_id,
        action=action,
        module=module,
        status=status,
        date_from=date_from,
        date_to=date_to,
    )

    result = await session.scalars(statement)

    return list(result.all())
