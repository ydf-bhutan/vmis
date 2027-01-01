import uuid
from typing import Any

from sqlalchemy import case, func, select
from sqlalchemy.engine import ScalarResult
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.coordinators.models import (
    CoordinatorApplication,
    CoordinatorApplicationDraft,
)
from app.modules.onboarding.services.common import WorkflowActor
from app.modules.users.repositories.users import undeleted_user_exists
from app.shared import PaginationParams, paginate_statement, status_counts
from app.shared.responses import paginate_mappings


async def own_drafts(
    actor: WorkflowActor,
    db: AsyncSession,
) -> ScalarResult[CoordinatorApplicationDraft]:
    rows = await db.scalars(
        select(CoordinatorApplicationDraft)
        .where(CoordinatorApplicationDraft.applicant_user_id == actor.user_id)
        .order_by(CoordinatorApplicationDraft.updated_at.desc())
    )
    return rows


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


def _visible_applications():
    return select(CoordinatorApplication).where(
        undeleted_user_exists(CoordinatorApplication.applicant_user_id)
    )


def _review_status():
    """An approved application stays in review until its PSEA certificate is too."""
    application = CoordinatorApplication
    return case(
        (
            application.status == "APPROVED",
            func.coalesce(application.psea_status, "PENDING"),
        ),
        else_=application.status,
    )


async def application_counts(db: AsyncSession) -> dict[str, int]:
    return await status_counts(
        db,
        _visible_applications(),
        _review_status(),
        ("PENDING", "REVISION_REQUIRED", "APPROVED", "REJECTED"),
    )


async def applications(db: AsyncSession, pagination: PaginationParams, **filters: Any):
    stmt = _visible_applications()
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
        stmt = stmt.where(_review_status() == review_status)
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
