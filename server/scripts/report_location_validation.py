"""Read-only geography counts and consistency checks, without connection secrets."""

import asyncio
import json

from sqlalchemy import func, select
from sqlalchemy.orm import aliased

from app.db.session import get_session_factory
from app.modules.locations.models import (
    Country,
    Location,
    LocationType,
    LocationTypeParentRule,
)
from app.modules.permissions.models import Permission
from app.modules.roles.models import Role, RolePermission
from app.modules.users import models as user_models  # noqa: F401


async def main() -> None:
    async with get_session_factory()() as session:
        counts = {}
        for model in [Country, LocationType, LocationTypeParentRule, Location]:
            counts[model.__tablename__] = await session.scalar(
                select(func.count()).select_from(model)
            )
        rows = await session.execute(
            select(LocationType.code, func.count(Location.id))
            .join(Country, Country.id == LocationType.country_id)
            .outerjoin(Location, Location.location_type_id == LocationType.id)
            .where(Country.iso2 == "BT")
            .group_by(LocationType.code)
            .order_by(LocationType.code)
        )
        counts["bhutan_nodes_by_type"] = dict(rows.all())
        codes = list(
            (
                await session.scalars(
                    select(Permission.code)
                    .join(RolePermission, RolePermission.permission_id == Permission.id)
                    .join(Role, Role.id == RolePermission.role_id)
                    .where(Role.code == "ADMIN", Permission.module == "locations")
                    .order_by(Permission.code)
                )
            ).all()
        )
        counts["admin_location_permissions"] = codes
        parent = aliased(Location)
        counts["active_children_under_inactive_parent"] = await session.scalar(
            select(func.count())
            .select_from(Location)
            .join(parent, Location.parent_id == parent.id)
            .where(Location.is_active.is_(True), parent.is_active.is_(False))
        )
        counts["type_country_mismatches"] = await session.scalar(
            select(func.count())
            .select_from(Location)
            .join(LocationType, Location.location_type_id == LocationType.id)
            .where(Location.country_id != LocationType.country_id)
        )
        counts["parent_country_mismatches"] = await session.scalar(
            select(func.count())
            .select_from(Location)
            .join(parent, Location.parent_id == parent.id)
            .where(Location.country_id != parent.country_id)
        )
        print(json.dumps(counts, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
