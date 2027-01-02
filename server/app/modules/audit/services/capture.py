"""Stage audit evidence in the caller's transaction."""

import uuid
from datetime import datetime
from typing import Any, NotRequired, Protocol, TypedDict, Unpack

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.models import AuditOutbox
from app.modules.audit.schemas.audit_log import Outcome
from app.modules.audit.services.snapshots import snapshot_event


class AuditFields(TypedDict):
    actor_user_id: uuid.UUID | None
    action: str
    entity_type: str
    entity_id: uuid.UUID
    changes: NotRequired[dict[str, Any] | None]
    outcome: NotRequired[Outcome]
    reason_code: NotRequired[str | None]
    system_name: NotRequired[str | None]
    target: NotRequired[dict[str, Any] | None]
    actor_roles: NotRequired[frozenset[str] | None]
    # Server-generated time shared with domain history; defaults to capture time.
    occurred_at: NotRequired[datetime | None]


class AuditRecorder(Protocol):
    async def __call__(
        self, db: AsyncSession, **fields: Unpack[AuditFields]
    ) -> None: ...


async def capture(db: AsyncSession, **fields: Unpack[AuditFields]) -> None:
    """Stage one event in the caller's transaction without contacting the broker."""
    event = await snapshot_event(db, **fields)
    db.add(AuditOutbox(id=event.id, payload=event.model_dump(mode="json")))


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
        await capture(
            db,
            actor_user_id=actor_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            changes=changes,
        )
