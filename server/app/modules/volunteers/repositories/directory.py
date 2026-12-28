"""Batched affiliation and place labels for already authorized directory rows."""

import uuid
from typing import Any

from sqlalchemy import ColumnElement, literal, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.locations.models import Country, Location, LocationType
from app.modules.organizations.models import Organization, OrganizationMembership
from app.modules.users.models import UserProfile

MAX_LOCATION_DEPTH = 63


async def directory_organizations(
    db: AsyncSession,
    user_ids: list[uuid.UUID],
    *,
    preferred_id: uuid.UUID | None = None,
) -> dict[uuid.UUID, str]:
    """Name one active affiliation each, using the portfolio's primary-first order.

    A preferred Organization / Institution wins so filtered rows show the match.
    """
    if not user_ids:
        return {}
    order: list[ColumnElement[Any]] = [
        OrganizationMembership.is_primary.desc(),
        OrganizationMembership.created_at.desc(),
        OrganizationMembership.id.asc(),
    ]
    if preferred_id is not None:
        order.insert(0, (OrganizationMembership.organization_id == preferred_id).desc())
    rows = await db.execute(
        select(OrganizationMembership.user_id, Organization.name)
        .join(Organization, Organization.id == OrganizationMembership.organization_id)
        .where(
            OrganizationMembership.user_id.in_(user_ids),
            OrganizationMembership.status == "ACTIVE",
        )
        .distinct(OrganizationMembership.user_id)
        .order_by(OrganizationMembership.user_id, *order)
    )
    return {user_id: name for user_id, name in rows}


async def directory_locations(
    db: AsyncSession, profiles: list[UserProfile]
) -> dict[uuid.UUID, str]:
    """Label current addresses as "place, Dzongkhag", adding countries abroad."""
    location_ids = {p.location_id for p in profiles if p.location_id}
    paths: dict[uuid.UUID, list[tuple[str, str]]] = {}
    location_countries: dict[uuid.UUID, uuid.UUID] = {}
    if location_ids:
        tree = (
            select(
                Location.id.label("origin_id"),
                Location.id,
                Location.parent_id,
                literal(0).label("depth"),
            )
            .where(Location.id.in_(location_ids))
            .cte("directory_location_paths", recursive=True)
        )
        tree = tree.union_all(
            select(tree.c.origin_id, Location.id, Location.parent_id, tree.c.depth + 1)
            .join(tree, Location.id == tree.c.parent_id)
            .where(tree.c.depth < MAX_LOCATION_DEPTH)
        )
        rows = await db.execute(
            select(
                tree.c.origin_id, Location.name, LocationType.code, Location.country_id
            )
            .join(Location, Location.id == tree.c.id)
            .join(LocationType, LocationType.id == Location.location_type_id)
            .order_by(tree.c.origin_id, tree.c.depth)
        )
        for origin_id, name, code, country_id in rows:
            paths.setdefault(origin_id, []).append((name, code))
            location_countries[origin_id] = country_id

    country_ids = {p.country_id for p in profiles if p.country_id}
    country_ids.update(location_countries.values())
    countries = (
        {
            country.id: country
            for country in await db.scalars(
                select(Country).where(Country.id.in_(country_ids))
            )
        }
        if country_ids
        else {}
    )
    labels = {}
    for profile in profiles:
        path = paths.get(profile.location_id, []) if profile.location_id else []
        country_id = profile.country_id or (
            location_countries.get(profile.location_id) if profile.location_id else None
        )
        country = countries.get(country_id) if country_id else None
        parts = []
        if path:
            parts.append(path[0][0])
            parents = path[1:]
            if parents:
                parts.append(
                    next(
                        (name for name, code in parents if code == "DZONGKHAG"),
                        parents[-1][0],
                    )
                )
        if country and (not parts or not country.is_bhutan):
            parts.append(country.name)
        if parts:
            labels[profile.user_id] = ", ".join(parts)
    return labels
