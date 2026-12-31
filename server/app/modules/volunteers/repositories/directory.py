"""Batched affiliation and place labels for already authorized directory rows."""

import uuid
from decimal import Decimal
from typing import Any

from fastapi import HTTPException
from sqlalchemy import ColumnElement, exists, func, literal, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.coordinators.services.scope import authorized_volunteers as authorized
from app.modules.coordinators.services.scope import managed_organization_scope
from app.modules.locations.models import Country, Location, LocationType
from app.modules.onboarding.services.common import WorkflowActor
from app.modules.organizations.models import Organization, OrganizationMembership
from app.modules.users.models import User, UserProfile, UserStatus
from app.modules.users.repositories.users import display_name
from app.modules.volunteers.repositories.person_filters import apply_person_filters
from app.shared import PaginationParams, paginate_statement
from app.shared.dates import business_today
from app.shared.responses import PaginationMeta


async def search_volunteers(
    search: str | None,
    organization_id: uuid.UUID | None,
    account_status: UserStatus | None,
    country_id: uuid.UUID | None,
    location_id: uuid.UUID | None,
    qualification_id: uuid.UUID | None,
    skill_id: uuid.UUID | None,
    min_age: int | None,
    max_age: int | None,
    min_hours: Decimal | None,
    max_hours: Decimal | None,
    actor: WorkflowActor,
    db: AsyncSession,
    pagination: PaginationParams,
) -> tuple[list[User], PaginationMeta]:
    statement = authorized(actor, read_only=True).outerjoin(
        UserProfile, UserProfile.user_id == User.id
    )
    statement = apply_person_filters(
        statement,
        today=business_today(),
        qualification_id=qualification_id,
        skill_id=skill_id,
        min_age=min_age,
        max_age=max_age,
        min_hours=min_hours,
        max_hours=max_hours,
    )
    if account_status:
        statement = statement.where(User.status == account_status)
    if country_id:
        statement = statement.where(UserProfile.country_id == country_id)
    if location_id:
        descendants = (
            select(Location.id).where(Location.id == location_id).cte(recursive=True)
        )
        descendants = descendants.union(
            select(Location.id).join(
                descendants, Location.parent_id == descendants.c.id
            )
        )
        statement = statement.where(
            UserProfile.location_id.in_(select(descendants.c.id))
        )
    if organization_id:
        if "volunteers.read_all" not in actor.permissions and (
            await db.scalar(
                select(Organization.id).where(
                    Organization.id == organization_id,
                    managed_organization_scope(actor.user_id, read_only=True),
                )
            )
            is None
        ):
            raise HTTPException(404, "Organization / Institution not found")
        statement = statement.where(
            exists(
                select(OrganizationMembership.id).where(
                    OrganizationMembership.user_id == User.id,
                    OrganizationMembership.organization_id == organization_id,
                    OrganizationMembership.status == "ACTIVE",
                )
            )
        )
    if search:
        statement = statement.where(
            or_(
                User.username.icontains(search, autoescape=True),
                User.email.icontains(search, autoescape=True),
                UserProfile.full_name.icontains(search, autoescape=True),
                func.concat_ws(
                    " ",
                    UserProfile.first_name,
                    UserProfile.last_name,
                ).icontains(search, autoescape=True),
            )
        )
    rows, meta = await paginate_statement(
        db, statement.order_by(func.lower(display_name()), User.id), pagination
    )
    return rows, meta


async def directory_profiles(
    db: AsyncSession,
    ids: list[uuid.UUID],
) -> dict[uuid.UUID, UserProfile]:
    profiles = {
        p.user_id: p
        for p in await db.scalars(
            select(UserProfile).where(UserProfile.user_id.in_(ids))
        )
    }
    return profiles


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
