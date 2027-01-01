import uuid
from collections.abc import Sequence
from typing import Any, Literal

from fastapi import HTTPException
from sqlalchemy import exists, func, or_, select
from sqlalchemy.engine import ScalarResult
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.coordinators.models import (
    AdministrativeAreaCoordinatorAssignment,
    OrganizationCoordinatorAssignment,
)
from app.modules.coordinators.models import (
    AdministrativeAreaCoordinatorAssignment as ACA,
)
from app.modules.coordinators.models import OrganizationCoordinatorAssignment as OCA
from app.modules.coordinators.services.scope import (
    area_descendants,
    live_assignment,
    role_exists,
)
from app.modules.locations.models import Location
from app.modules.organizations.models import Organization
from app.modules.users.models import User, UserProfile, UserStatus
from app.modules.users.repositories.users import display_name
from app.shared import PaginationParams, paginate_statement
from app.shared.responses import PaginationMeta, paginate_mappings


def coordinator_name(profile: UserProfile | None) -> str | None:
    if profile is None:
        return None
    parts = [
        part.strip()
        for part in (profile.first_name, profile.last_name)
        if part and part.strip()
    ]
    return " ".join(parts) or (profile.full_name or "").strip() or None


INACTIVE_ACCOUNT = User.status.in_([UserStatus.SUSPENDED, UserStatus.DEACTIVATED])


def _assigned(model: type[OCA] | type[ACA], active: bool):
    return select(model.id).where(model.user_id == User.id, model.is_active == active)


async def coordinator_counts(active: bool, db: AsyncSession) -> dict[str, int]:
    """Who the list shows, by account and by type. Someone can hold both types."""
    org, area = exists(_assigned(OCA, active)), exists(_assigned(ACA, active))
    row = (
        await db.execute(
            select(
                func.count().filter(INACTIVE_ACCOUNT).label("INACTIVE"),
                func.count().filter(org).label("ORGANIZATION"),
                func.count().filter(area).label("ADMINISTRATIVE_AREA"),
            )
            .select_from(User)
            .where(User.deleted_at.is_(None), or_(org, area))
        )
    ).one()
    return dict(row._mapping)


async def find_coordinators(
    assignment_type: Literal["ORGANIZATION", "ADMINISTRATIVE_AREA"] | None,
    organization_id: uuid.UUID | None,
    administrative_area_id: uuid.UUID | None,
    active: bool,
    search: str | None,
    account_status: UserStatus | Literal["INACTIVE"] | None,
    db: AsyncSession,
    pagination: PaginationParams,
) -> tuple[list[User], PaginationMeta]:
    org, area = _assigned(OCA, active), _assigned(ACA, active)
    if organization_id:
        org = org.where(OCA.organization_id == organization_id)
    if administrative_area_id:
        area = area.where(ACA.administrative_area_id == administrative_area_id)
    condition = (
        exists(org)
        if assignment_type == "ORGANIZATION" or organization_id
        else (
            exists(area)
            if assignment_type == "ADMINISTRATIVE_AREA" or administrative_area_id
            else or_(exists(org), exists(area))
        )
    )
    stmt = (
        select(User)
        .outerjoin(UserProfile, UserProfile.user_id == User.id)
        .where(User.deleted_at.is_(None), condition)
    )
    if account_status == "INACTIVE":
        stmt = stmt.where(INACTIVE_ACCOUNT)
    elif account_status:
        stmt = stmt.where(User.status == account_status)
    if search:
        stmt = stmt.where(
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
        db, stmt.order_by(func.lower(display_name()), User.id), pagination
    )
    return rows, meta


async def coordinator_profiles(
    db: AsyncSession,
    rows: Sequence[User],
) -> dict[uuid.UUID, UserProfile]:
    profiles = {
        p.user_id: p
        for p in await db.scalars(
            select(UserProfile).where(UserProfile.user_id.in_([u.id for u in rows]))
        )
    }
    return profiles


async def assignment_history(
    user_id: uuid.UUID,
    db: AsyncSession,
) -> tuple[ScalarResult[OCA], ScalarResult[ACA]]:
    orgs = await db.scalars(
        select(OCA)
        .where(OCA.user_id == user_id)
        .order_by(OCA.started_at.desc(), OCA.id)
    )
    areas = await db.scalars(
        select(ACA)
        .where(ACA.user_id == user_id)
        .order_by(ACA.started_at.desc(), ACA.id)
    )
    return orgs, areas


async def organization_assignments(
    organization_id: uuid.UUID,
    db: AsyncSession,
    pagination: PaginationParams,
) -> tuple[list[OCA], PaginationMeta]:
    rows, meta = await paginate_statement(
        db,
        select(OCA)
        .where(OCA.organization_id == organization_id)
        .order_by(OCA.started_at.desc(), OCA.id),
        pagination,
    )
    return rows, meta


async def area_assignments(
    area_id: uuid.UUID,
    db: AsyncSession,
    pagination: PaginationParams,
) -> tuple[list[ACA], PaginationMeta]:
    rows, meta = await paginate_statement(
        db,
        select(ACA)
        .where(ACA.administrative_area_id == area_id)
        .order_by(ACA.started_at.desc(), ACA.id),
        pagination,
    )
    return rows, meta


async def require_coordinator(
    user_id: uuid.UUID,
    db: AsyncSession,
) -> None:
    assignment = or_(
        exists(select(OCA.id).where(OCA.user_id == User.id)),
        exists(select(ACA.id).where(ACA.user_id == User.id)),
    )
    if (
        await db.scalar(
            select(User.id).where(
                User.id == user_id, User.deleted_at.is_(None), assignment
            )
        )
        is None
    ):
        raise HTTPException(404, "Coordinator not found")


async def scoped_cluster_coordinators(
    db: AsyncSession,
    pagination: PaginationParams,
    *,
    viewer_id: uuid.UUID,
    search: str | None,
):
    assignment = OrganizationCoordinatorAssignment
    name = display_name()
    stmt = (
        select(
            assignment.id,
            assignment.user_id,
            name.label("full_name"),
            Organization.name.label("organization_name"),
            assignment.started_at,
        )
        .select_from(assignment)
        .join(Organization, Organization.id == assignment.organization_id)
        .join(User, User.id == assignment.user_id)
        .outerjoin(UserProfile, UserProfile.user_id == User.id)
        .where(
            Organization.status == "ACTIVE",
            Organization.location_id.in_(area_descendants(viewer_id, read_only=True)),
            User.deleted_at.is_(None),
            User.status == UserStatus.ACTIVE,
            live_assignment(assignment),
            role_exists(User.id, "CLUSTER_COORDINATOR"),
        )
    )
    if search and (term := search.strip()):
        stmt = stmt.where(
            name.icontains(term, autoescape=True)
            | Organization.name.icontains(term, autoescape=True)
        )
    return await paginate_mappings(
        db, stmt.order_by(name, Organization.name, assignment.id), pagination
    )


async def directory_assignments(
    db: AsyncSession,
    user_ids: list[uuid.UUID],
    *,
    active: bool,
    assignment_type: str | None = None,
    organization_id: uuid.UUID | None = None,
    administrative_area_id: uuid.UUID | None = None,
) -> dict[uuid.UUID, list[dict[str, Any]]]:
    """List each person's assignments matching the directory filters, newest first."""
    if not user_ids:
        return {}
    by_organization = bool(assignment_type == "ORGANIZATION" or organization_id)
    by_area = not by_organization and bool(
        assignment_type == "ADMINISTRATIVE_AREA" or administrative_area_id
    )
    found: dict[uuid.UUID, list[dict[str, Any]]] = {}

    async def collect(kind: str, model, target, target_id, selected_id):
        stmt = (
            select(
                model.user_id,
                model.id,
                target.name.label("target_name"),
                model.started_at,
                model.ended_at,
            )
            .join(target, target.id == target_id)
            .where(model.user_id.in_(user_ids), model.is_active == active)
        )
        if selected_id is not None:
            stmt = stmt.where(target_id == selected_id)
        for row in (await db.execute(stmt)).mappings():
            found.setdefault(row["user_id"], []).append(
                {
                    "assignment_type": kind,
                    **{key: value for key, value in row.items() if key != "user_id"},
                }
            )

    if not by_area:
        model = OrganizationCoordinatorAssignment
        await collect(
            "ORGANIZATION", model, Organization, model.organization_id, organization_id
        )
    if not by_organization:
        area = AdministrativeAreaCoordinatorAssignment
        await collect(
            "ADMINISTRATIVE_AREA",
            area,
            Location,
            area.administrative_area_id,
            administrative_area_id,
        )
    for rows in found.values():
        rows.sort(key=lambda row: (row["started_at"], str(row["id"])), reverse=True)
    return found


async def assignment_exists(
    db: AsyncSession,
    model: type[OrganizationCoordinatorAssignment]
    | type[AdministrativeAreaCoordinatorAssignment],
    user_id: uuid.UUID,
    target_id: uuid.UUID,
) -> bool:
    column = (
        OrganizationCoordinatorAssignment.organization_id
        if model is OrganizationCoordinatorAssignment
        else AdministrativeAreaCoordinatorAssignment.administrative_area_id
    )
    return (
        await db.scalar(
            select(model.id)
            .where(
                model.user_id == user_id, column == target_id, model.is_active.is_(True)
            )
            .limit(1)
        )
        is not None
    )
