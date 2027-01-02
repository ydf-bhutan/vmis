import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.db.session import get_db
from app.modules.onboarding.services.common import (
    WorkflowActor,
    require_actor_permission,
)
from app.modules.onboarding.services.review_policy import get_programme_settings
from app.modules.volunteers.models.application import ApplicationStatus
from app.modules.volunteers.repositories.applications import application_counts
from app.modules.volunteers.schemas.applications import (
    ApplicationDetail,
    ApplicationSummary,
    Decision,
)
from app.modules.volunteers.services import registration
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    pagination_params,
)

review_access = require_actor_permission(registration.REVIEW_PERMISSION)

router = APIRouter(
    prefix="/api/v1/admin/volunteer-applications",
    tags=["Volunteer application review"],
    dependencies=[Depends(review_access)],
)


@router.get("", response_model=PaginatedApiResponse[ApplicationSummary])
async def list_queue(
    status: ApplicationStatus = "PENDING",
    pagination: PaginationParams = Depends(pagination_params),
    db: AsyncSession = Depends(get_db),
):
    return await registration.review_queue(db, pagination, status)


@router.get("/summary", response_model=ApiResponse[dict[str, int]])
async def queue_summary(db: AsyncSession = Depends(get_db)):
    return {"data": await application_counts(db)}


@router.get("/{identifier}", response_model=ApiResponse[ApplicationDetail])
async def read_application(
    identifier: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_programme_settings),
):
    return {"data": await registration.application_detail(db, settings, identifier)}


@router.post("/{identifier}/decision", response_model=ApiResponse[ApplicationDetail])
async def decide_application(
    identifier: uuid.UUID,
    decision: Decision,
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_programme_settings),
    actor: WorkflowActor = Depends(review_access),
):
    await registration.decide(db, actor, settings, identifier, decision)
    return {"data": await registration.application_detail(db, settings, identifier)}
