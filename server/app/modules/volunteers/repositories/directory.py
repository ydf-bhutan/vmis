"""Batched affiliation and place labels for already authorized directory rows."""

import uuid
from decimal import Decimal
from typing import Any, Literal

from fastapi import HTTPException
from sqlalchemy import ColumnElement, exists, func, literal, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.coordinators.services.scope import authorized_volunteers as authorized
from app.modules.coordinators.services.scope import managed_organization_scope
from app.modules.locations.models import Location, LocationType
from app.modules.onboarding.services.common import WorkflowActor
from app.modules.organizations.models import Organization, OrganizationMembership
from app.modules.users.models import User, UserProfile, UserStatus
from app.modules.users.repositories.users import INACTIVE_ACCOUNT, display_name
from app.modules.volunteers.repositories.person_filters import apply_person_filters
from app.shared import PaginationParams, paginate_statement
from app.shared.dates import business_today
from app.shared.responses import PaginationMeta

MissingDetail = Literal["ADDRESS", "ORGANIZATION"]
# Both need a UserProfile outer join.
MISSING: dict[MissingDetail, ColumnElement[bool]] = {
    "ADDRESS": UserProfile.location_id.is_(None),
    "ORGANIZATION": ~exists(
        select(OrganizationMembership.id).where(
            OrganizationMembership.user_id == User.id,
            OrganizationMembership.status == "ACTIVE",
        )
    ),
}


def directory_people(actor: WorkflowActor):
    return authorized(actor, read_only=True).outerjoin(
        UserProfile, UserProfile.user_id == User.id
    )


async def volunteer_counts(actor: WorkflowActor, db: AsyncSession) -> dict[str, int]:
    """Who the directory shows, by account status and by missing detail."""
    row = (
        await db.execute(
            directory_people(actor).with_only_columns(
                func.count().filter(MISSING["ADDRESS"]).label("NO_ADDRESS"),
                func.count().filter(MISSING["ORGANIZATION"]).label("NO_ORGANIZATION"),
                func.count().filter(INACTIVE_ACCOUNT).label("INACTIVE"),
                func.count().filter(User.status == UserStatus.ACTIVE).label("ACTIVE"),
                maintain_column_froms=True,
            )
        )
    ).one()
    return dict(row._mapping)


async def search_volunteers(
    search: str | None,
    organization_id: uuid.UUID | None,
    account_status: UserStatus | Literal["INACTIVE"] | None,
    missing: MissingDetail | None,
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
    statement = directory_people(actor)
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
    if missing:
        statement = statement.where(MISSING[missing])
    if account_status == "INACTIVE":
        statement = statement.where(INACTIVE_ACCOUNT)
    elif account_status:
        statement = statement.where(User.status == account_status)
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
    """Label current addresses as "place, Dzongkhag"."""
    location_ids = {p.location_id for p in profiles if p.location_id}
    paths: dict[uuid.UUID, list[tuple[str, str]]] = {}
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
            select(tree.c.origin_id, Location.name, LocationType.code)
            .join(Location, Location.id == tree.c.id)
            .join(LocationType, LocationType.id == Location.location_type_id)
            .order_by(tree.c.origin_id, tree.c.depth)
        )
        for origin_id, name, code in rows:
            paths.setdefault(origin_id, []).append((name, code))

    labels = {}
    for profile in profiles:
        path = paths.get(profile.location_id) if profile.location_id else None
        if not path:
            continue
        (place, _), *parents = path
        district = next((name for name, code in parents if code == "DZONGKHAG"), None)
        labels[profile.user_id] = f"{place}, {district}" if district else place
    return labels
