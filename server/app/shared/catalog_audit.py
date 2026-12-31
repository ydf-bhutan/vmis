"""Audit evidence shared by the skill, occupation, event type and framework catalogs."""

import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.services.capture import capture
from app.modules.audit.services.snapshots import changed_values

ENTITY_TYPES = {
    "skills": "skill",
    "occupations": "occupation",
    "event_types": "event_type",
    "focus_areas": "focus_area",
    "sdgs": "sdg",
    "gnh_pillars": "gnh_pillar",
}


def catalog_state(row: Any) -> dict[str, Any]:
    """Read the auditable values; an SDG also carries its goal number."""
    return {
        key: getattr(row, key)
        for key in ("name", "description", "is_active", "goal_number")
        if hasattr(row, key)
    }


async def record_catalog_change(
    session: AsyncSession,
    row: Any,
    actor_id: uuid.UUID,
    action: str,
    *,
    before: dict[str, Any] | None = None,
) -> None:
    """Stage one event. Edits and status changes need ``before``."""
    state = catalog_state(row)
    recorded = {key: value for key, value in state.items() if key != "description"}
    if before is not None:
        changes = changed_values(before, state, names_only={"description"})
        if not changes:
            return
    elif action == "DELETED":
        changes = {"before": recorded, "after": None}
    else:
        changes = recorded
    entity_type = ENTITY_TYPES[row.__tablename__]
    await capture(
        session,
        actor_user_id=actor_id,
        action=f"{entity_type.upper()}_{action}",
        entity_type=entity_type,
        entity_id=row.id,
        target={"name": row.name},
        changes=changes,
    )
