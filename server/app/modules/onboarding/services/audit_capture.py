"""Temporary direct-write bridge for domains awaiting their audit rollout."""

import uuid
from typing import Any, Unpack

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.capture import (
    AuditFields,
    account_snapshot,
    snapshot_event,
    target_snapshot,
)
from app.modules.audit.models import AuditLog

__all__ = ["account_snapshot", "record", "record_access", "target_snapshot"]


async def record(db: AsyncSession, **fields: Unpack[AuditFields]) -> None:
    event = await snapshot_event(db, **fields)
    db.add(AuditLog(**event.model_dump()))


async def record_access(
    db: AsyncSession,
    actor_id: uuid.UUID,
    action: str,
    entity_type: str,
    entity_id: uuid.UUID,
    changes: dict[str, Any],
) -> None:
    """Commit evidence before returning a protected export response."""
    from app.modules.onboarding.services.common import mutation

    async with mutation(db):
        await record(
            db,
            actor_user_id=actor_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            changes=changes,
        )
