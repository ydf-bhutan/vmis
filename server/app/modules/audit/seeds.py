"""Audit evidence for operator-run seed commands."""

import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.services.capture import capture

SEED_ENTITY_ID = uuid.UUID(int=1)


async def record_seed(
    db: AsyncSession,
    *,
    action: str,
    entity_type: str,
    counts: dict[str, int],
    system_name: str,
) -> None:
    """Summarize a seed run in one event; a run without changes adds none."""
    changes: dict[str, Any] = {key: value for key, value in counts.items() if value}
    if changes:
        await capture(
            db,
            actor_user_id=None,
            action=action,
            entity_type=entity_type,
            entity_id=SEED_ENTITY_ID,
            changes=changes,
            system_name=system_name,
        )


async def record_catalog_seed(db: AsyncSession, counts: dict[str, int]) -> None:
    await record_seed(
        db,
        action="REFERENCE_CATALOGS_SEEDED",
        entity_type="catalog_import",
        counts=counts,
        system_name="Catalog seed",
    )
