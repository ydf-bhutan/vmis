"""Audited, non-cascading geography deletion with referential/race protection."""

import uuid
from typing import Literal, cast

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import Base
from app.modules.locations.models import Country, Location, LocationType
from app.modules.locations.services.common import (
    conflict,
    found,
    lock_country,
    mutation,
)
from app.modules.onboarding.models import AuditLog

Resource = Literal["countries", "types", "areas"]
MODELS: dict[Resource, type[Country] | type[LocationType] | type[Location]] = {
    "countries": Country,
    "types": LocationType,
    "areas": Location,
}
LABELS = {"countries": "country", "types": "location type", "areas": "location"}


async def require_unreferenced(session: AsyncSession, row) -> None:
    """Check every mapped FK, including historical/inactive and SET NULL references.

    Lock the target before calling this. PostgreSQL's FK key-share locks serialize
    concurrent assignments with this FOR UPDATE lock. Database FKs remain the
    final safety net; never cascade or detach another module's records.
    """
    target = row.__table__
    checks = {}
    for table in Base.metadata.tables.values():
        for foreign_key in table.foreign_keys:
            if foreign_key.column.table is target and foreign_key.column.name == "id":
                key = (table.name, foreign_key.parent.name)
                checks[key] = select(table).where(foreign_key.parent == row.id).exists()
    if not checks:
        return
    values = (await session.execute(select(*checks.values()))).one()
    dependents = sorted(
        {
            "child locations"
            if table == "locations" and column == "parent_id"
            else table.replace("_", " ")
            for (table, column), exists in zip(checks, values, strict=True)
            if exists
        }
    )
    if dependents:
        conflict(
            f"Cannot delete: referenced by {', '.join(dependents)}. Remove unused dependencies first, or deactivate this record to retain existing references."
        )


def audit_delete(
    session: AsyncSession,
    row,
    entity: str,
    actor_id: uuid.UUID | None,
    *,
    reason: str | None = None,
) -> None:
    fields = (
        "name",
        "code",
        "iso2",
        "iso3",
        "country_id",
        "location_type_id",
        "parent_id",
        "is_active",
        "level_order",
        "category",
    )
    before = {
        key: str(value) if isinstance(value, uuid.UUID) else value
        for key in fields
        if (value := getattr(row, key, None)) is not None
    }
    session.add(
        AuditLog(
            actor_user_id=actor_id,
            action=f"{entity.upper()}_DELETED",
            entity_type=entity,
            entity_id=row.id,
            changes={
                "before": before,
                "after": None,
                **({"reason": reason} if reason else {}),
            },
        )
    )


async def remove(
    session: AsyncSession,
    resource: Resource,
    identifier: uuid.UUID,
    actor_id: uuid.UUID,
) -> None:
    model = MODELS[resource]
    async with mutation(session):
        initial = cast(
            Country | LocationType | Location,
            found(await session.get(model, identifier), LABELS[resource].title()),
        )
        await lock_country(
            session, initial.id if isinstance(initial, Country) else initial.country_id
        )
        row = found(
            await session.scalar(
                select(model)
                .where(model.id == identifier)
                .with_for_update()
                .execution_options(populate_existing=True)
            ),
            LABELS[resource].title(),
        )
        await require_unreferenced(session, row)
        audit_delete(
            session,
            row,
            {"countries": "country", "types": "location_type", "areas": "location"}[
                resource
            ],
            actor_id,
        )
        await session.delete(row)
        await session.flush()
