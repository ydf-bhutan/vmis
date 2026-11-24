import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.coordinators.models import (
    AdministrativeAreaCoordinatorAssignment,
    CoordinatorApplication,
    OrganizationCoordinatorAssignment,
)
from app.modules.users.repositories.users import undeleted_user_exists
from app.shared import PaginationParams, paginate_statement


async def applications(db: AsyncSession, pagination: PaginationParams, **filters: Any):
    stmt = select(CoordinatorApplication).where(
        undeleted_user_exists(CoordinatorApplication.applicant_user_id)
    )
    for key in (
        "status",
        "application_type",
        "organization_id",
        "administrative_area_id",
        "applicant_user_id",
    ):
        if filters.get(key) is not None:
            stmt = stmt.where(getattr(CoordinatorApplication, key) == filters[key])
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
