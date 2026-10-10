import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.onboarding.models import AuditLog
from app.modules.onboarding.repositories import audit as repository
from app.modules.onboarding.schemas.audit import AuditIdentity, AuditLogRead
from app.modules.onboarding.services.common import found
from app.shared import PaginationParams


async def project(db: AsyncSession, logs: list[AuditLog]) -> list[AuditLogRead]:
    identifiers = {log.actor_user_id for log in logs if log.actor_user_id}
    identifiers.update(log.entity_id for log in logs if log.entity_type == "user")
    accounts = await repository.identities(db, identifiers)
    return [
        AuditLogRead(
            id=log.id,
            created_at=log.created_at,
            action=log.action,
            entity_type=log.entity_type,
            entity_id=log.entity_id,
            actor=AuditIdentity(
                **accounts.get(
                    log.actor_user_id,
                    {
                        "id": log.actor_user_id,
                        "name": "System"
                        if log.actor_user_id is None
                        else "Unavailable account",
                        "email": None,
                    },
                )
            ),
            target=AuditIdentity(
                **(
                    accounts.get(
                        log.entity_id,
                        {
                            "id": log.entity_id,
                            "name": log.entity_type.replace("_", " ").title(),
                            "email": None,
                        },
                    )
                    if log.entity_type == "user"
                    else {
                        "id": log.entity_id,
                        "name": log.entity_type.replace("_", " ").title(),
                        "email": None,
                    }
                )
            ),
            changes=log.changes,
        )
        for log in logs
    ]


async def list_logs(
    db: AsyncSession,
    pagination: PaginationParams,
    search: str | None,
    action: str | None,
):
    logs, meta = await repository.list_logs(db, pagination, search, action)
    return await project(db, logs), meta


async def get_log(db: AsyncSession, identifier: uuid.UUID):
    log = found(await repository.get_log(db, identifier), "Audit event")
    return (await project(db, [log]))[0]
