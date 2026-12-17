import uuid
from typing import Any

from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.coordinators.models import (
    AdministrativeAreaCoordinatorAssignment,
    CoordinatorApplication,
    OrganizationCoordinatorAssignment,
)
from app.modules.coordinators.services.scope import (
    area_descendants,
    live_assignment,
    role_exists,
)
from app.modules.locations.models import Location
from app.modules.organizations.models import Organization
from app.modules.users.models import User, UserProfile, UserStatus
from app.modules.users.repositories.users import display_name, undeleted_user_exists
from app.shared import PaginationParams, paginate_statement
from app.shared.responses import paginate_mappings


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


async def own_application_summaries(
    db: AsyncSession,
    pagination: PaginationParams,
    *,
    applicant_user_id: uuid.UUID,
    status: str | None,
    application_type: str | None,
):
    application = CoordinatorApplication
    stmt = select(
        application.id,
        application.application_type,
        application.status,
        application.submitted_at,
        application.psea_certificate_file_id.is_not(None).label("has_psea_certificate"),
        application.psea_status,
    ).where(
        application.applicant_user_id == applicant_user_id,
        undeleted_user_exists(application.applicant_user_id),
    )
    if status is not None:
        stmt = stmt.where(application.status == status)
    if application_type is not None:
        stmt = stmt.where(application.application_type == application_type)
    return await paginate_mappings(
        db, stmt.order_by(application.submitted_at.desc(), application.id), pagination
    )


async def applications(db: AsyncSession, pagination: PaginationParams, **filters: Any):
    stmt = select(CoordinatorApplication).where(
        undeleted_user_exists(CoordinatorApplication.applicant_user_id)
    )
    for key in (
        "status",
        "psea_status",
        "application_type",
        "organization_id",
        "administrative_area_id",
        "applicant_user_id",
    ):
        if filters.get(key) is not None:
            stmt = stmt.where(getattr(CoordinatorApplication, key) == filters[key])
    if (review_status := filters.get("review_status")) is not None:
        application = CoordinatorApplication
        stmt = stmt.where(
            case(
                (
                    application.status == "APPROVED",
                    func.coalesce(application.psea_status, "PENDING"),
                ),
                else_=application.status,
            )
            == review_status
        )
    if filters.get("submitted_from"):
        stmt = stmt.where(
            CoordinatorApplication.submitted_at >= filters["submitted_from"]
        )
    if filters.get("submitted_to"):
        stmt = stmt.where(
            CoordinatorApplication.submitted_at <= filters["submitted_to"]
        )
    if filters.get("search"):
        stmt = stmt.where(
            CoordinatorApplication.reason.icontains(filters["search"], autoescape=True)
        )
    return await paginate_statement(
        db,
        stmt.order_by(
            CoordinatorApplication.submitted_at.desc(), CoordinatorApplication.id
        ),
        pagination,
    )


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
