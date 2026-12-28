import csv
import io
import json
import uuid

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import Base
from app.modules.audit import repository
from app.modules.audit.capture import (
    ACCOUNT_TYPES,
    TARGETS,
    safe_changes,
)
from app.modules.audit.models import AuditLog
from app.modules.audit.schemas import (
    AuditFilters,
    AuditIdentity,
    AuditLogRead,
)
from app.modules.onboarding.services.common import found
from app.modules.permissions.services.authorization import has_permission
from app.modules.users.models import User
from app.modules.users.services.management_scope import require_target
from app.shared import PaginationParams


def project(
    log: AuditLog,
    *,
    source_unavailable: bool | None = None,
    live_user_url: str | None = None,
) -> AuditLogRead:
    actor, target = log.actor_snapshot or {}, log.target_snapshot or {}
    return AuditLogRead(
        id=log.id,
        created_at=log.created_at,
        action=log.action,
        entity_type=log.entity_type,
        entity_id=log.entity_id,
        outcome=log.outcome or "unavailable",
        reason_code=log.reason_code,
        correlation_id=log.correlation_id,
        actor=AuditIdentity(
            id=log.actor_user_id,
            name=actor.get("name") or "Unavailable",
            email=actor.get("email"),
            type=log.actor_type or "unavailable",
            roles=actor.get("roles", []),
        ),
        target=AuditIdentity(
            id=log.entity_id,
            name=target.get("name") or "Unavailable",
            email=target.get("email"),
            type=log.entity_type,
            scope={
                key: value
                for key, value in target.items()
                if key not in {"name", "email"} and isinstance(value, str)
            },
            source_unavailable=source_unavailable,
            live_user_url=live_user_url,
        ),
        changes=safe_changes(log.changes, log.entity_type),
    )


async def list_logs(
    db: AsyncSession, pagination: PaginationParams, filters: AuditFilters
):
    logs, meta = await repository.list_logs(db, pagination, filters)
    return [project(log) for log in logs], meta


async def get_log(db: AsyncSession, identifier: uuid.UUID, viewer: User):
    log = found(await repository.get_log(db, identifier), "Audit event")
    unavailable = None
    live_user_url = None
    if log.entity_type in ACCOUNT_TYPES:
        unavailable = not bool(
            await db.scalar(
                select(User.id).where(
                    User.id == log.entity_id, User.deleted_at.is_(None)
                )
            )
        )
        if not unavailable and await has_permission(db, viewer.id, "users.read"):
            try:
                await require_target(db, viewer, log.entity_id)
            except HTTPException:
                pass
            else:
                live_user_url = f"/dashboard/users/{log.entity_id}"
    elif log.entity_type in TARGETS:
        table = Base.metadata.tables.get(TARGETS[log.entity_type][0])
        if table is not None:
            statement = select(table.c.id).where(table.c.id == log.entity_id)
            if "deleted_at" in table.c:
                statement = statement.where(table.c.deleted_at.is_(None))
            unavailable = not bool(await db.scalar(statement))
    return project(log, source_unavailable=unavailable, live_user_url=live_user_url)


def export_csv(logs: list[AuditLogRead]) -> str:
    def cell(value: object) -> str:
        text = "" if value is None else str(value)
        if text.startswith(("\t", "\r", "\n")) or text.lstrip().startswith(
            ("=", "+", "-", "@", "＝", "＋", "－", "＠")
        ):
            return "'" + text
        return text

    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, quoting=csv.QUOTE_ALL)
    writer.writerow(
        (
            "Event ID",
            "UTC timestamp",
            "Actor ID",
            "Actor",
            "Actor email",
            "Actor type",
            "Action",
            "Target type",
            "Target ID",
            "Target",
            "Target email",
            "Outcome",
            "Reason code",
            "Correlation ID",
            "Changes",
        )
    )
    for log in logs:
        writer.writerow(
            map(
                cell,
                (
                    log.id,
                    log.created_at.isoformat(),
                    log.actor.id,
                    log.actor.name,
                    log.actor.email,
                    log.actor.type,
                    log.action,
                    log.entity_type,
                    log.entity_id,
                    log.target.name,
                    log.target.email,
                    log.outcome,
                    log.reason_code,
                    log.correlation_id,
                    json.dumps(log.changes),
                ),
            )
        )
    return "\ufeff" + buffer.getvalue()
