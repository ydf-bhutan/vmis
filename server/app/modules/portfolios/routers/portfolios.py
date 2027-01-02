"""Private portfolios: own edits and purpose-specific staff read access."""

import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.db.session import get_db
from app.modules.coordinators.services.scope import authorized_volunteers
from app.modules.files.routers.dependencies import get_file_service
from app.modules.files.services import FileService
from app.modules.onboarding.services.common import (
    WorkflowActor,
    found,
    get_actor,
    require_actor_permission,
    require_any_actor_permission,
)
from app.modules.onboarding.services.review_policy import (
    get_programme_settings as get_settings,
)
from app.modules.organizations.services.memberships import declare_profile_affiliation
from app.modules.portfolios.schemas.drafts import (
    ProfileDraftFinish,
    ProfileDraftRead,
    ProfileDraftSave,
    ProfileDraftVersion,
)
from app.modules.portfolios.schemas.event_experience import EventExperience
from app.modules.portfolios.schemas.portfolio import (
    ManagedPortfolioUpdate,
    PortfolioCompleteInput,
    PortfolioPersonalUpdate,
    PortfolioRead,
    ProfileOrganizationInput,
)
from app.modules.portfolios.services import draft_submission as draft_submission_service
from app.modules.portfolios.services import draft_views as draft_views_service
from app.modules.portfolios.services import drafts as drafts_service
from app.modules.portfolios.services.access import (
    can_view_account,
    coordinator_accounts,
    managed_profile_user,
)
from app.modules.portfolios.services.event_experience import list_experience
from app.modules.portfolios.services.portfolios import (
    complete_portfolio,
    portfolio_view,
    update_managed_portfolio,
)
from app.modules.users.models import User
from app.modules.volunteers.schemas.profile import (
    OwnPersonalProfileResponse,
    PersonalProfileUpdate,
    VolunteerProfileResponse,
    VolunteerProfileUpdate,
)
from app.modules.volunteers.services.profiles import update_personal, update_volunteer
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    pagination_params,
)

router = APIRouter(prefix="/api/v1", tags=["Private portfolios"])


@router.get("/me/portfolio/draft", response_model=ApiResponse[ProfileDraftRead | None])
async def read_draft(
    actor: WorkflowActor = Depends(get_actor), db: AsyncSession = Depends(get_db)
):
    row = await draft_views_service.own(db, actor)
    return {"data": await draft_views_service.detail(db, row) if row else None}


@router.put("/me/portfolio/draft", response_model=ApiResponse[ProfileDraftRead])
async def save_draft(
    data: ProfileDraftSave,
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
    files: FileService = Depends(get_file_service),
):
    return {
        "data": await draft_views_service.detail(
            db, await drafts_service.save(db, actor, data, files)
        )
    }


@router.post("/me/portfolio/draft/finish", response_model=ApiResponse[PortfolioRead])
async def finish_draft(
    data: ProfileDraftFinish,
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
    files: FileService = Depends(get_file_service),
):
    return {
        "data": await draft_submission_service.finish(
            db, actor, data.version, settings, files, join_volunteer=data.join_volunteer
        )
    }


@router.delete("/me/portfolio/draft", status_code=204)
async def discard_draft(
    data: ProfileDraftVersion,
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
):
    await drafts_service.discard(db, actor, data.version)
    return Response(status_code=204)


@router.get("/me/portfolio", response_model=ApiResponse[PortfolioRead])
async def own_portfolio(
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    actor.require("profile.read")
    user = found(await db.get(User, actor.user_id), "User")
    return {"data": await portfolio_view(db, user, actor, settings)}


@router.patch(
    "/me/portfolio/personal", response_model=ApiResponse[OwnPersonalProfileResponse]
)
async def personal(
    data: PortfolioPersonalUpdate,
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
):
    return {
        "data": await update_personal(
            db, actor, PersonalProfileUpdate(**data.model_dump(exclude_unset=True))
        )
    }


@router.patch(
    "/me/portfolio/participation", response_model=ApiResponse[VolunteerProfileResponse]
)
async def participation(
    data: VolunteerProfileUpdate,
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
):
    return {"data": await update_volunteer(db, actor, data)}


@router.put("/me/portfolio", response_model=ApiResponse[PortfolioRead])
async def complete(
    data: PortfolioCompleteInput,
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    return {"data": await complete_portfolio(db, actor, data, settings)}


@router.put("/me/portfolio/organization", response_model=ApiResponse[PortfolioRead])
async def organization(
    data: ProfileOrganizationInput,
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    await declare_profile_affiliation(
        db,
        actor,
        settings,
        data.organization_id,
        data.application_message_html,
    )
    user = found(await db.get(User, actor.user_id), "User")
    return {"data": await portfolio_view(db, user, actor, settings)}


@router.get(
    "/admin/users/{user_id}/portfolio", response_model=ApiResponse[PortfolioRead]
)
async def managed_user_portfolio(
    user_id: uuid.UUID,
    response: Response,
    actor: WorkflowActor = Depends(require_actor_permission("users.read")),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    user = await managed_profile_user(db, actor, user_id)
    response.headers["Cache-Control"] = "no-store"
    return {"data": await portfolio_view(db, user, actor, settings)}


@router.patch(
    "/admin/users/{user_id}/portfolio", response_model=ApiResponse[PortfolioRead]
)
async def update_managed_user_portfolio(
    user_id: uuid.UUID,
    data: ManagedPortfolioUpdate,
    response: Response,
    actor: WorkflowActor = Depends(require_actor_permission("users.update")),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    await managed_profile_user(db, actor, user_id)
    response.headers["Cache-Control"] = "no-store"
    return {"data": await update_managed_portfolio(db, actor, user_id, data, settings)}


@router.get(
    "/admin/volunteers/{user_id}/portfolio", response_model=ApiResponse[PortfolioRead]
)
@router.get(
    "/coordinator/volunteers/{user_id}/portfolio",
    response_model=ApiResponse[PortfolioRead],
)
async def volunteer_portfolio(
    user_id: uuid.UUID,
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    user = found(
        await db.scalar(
            authorized_volunteers(actor, read_only=True).where(User.id == user_id)
        ),
        "Volunteer",
    )
    portfolio = await portfolio_view(db, user, actor, settings)
    portfolio.can_view_account = await can_view_account(db, actor, user_id)
    return {"data": portfolio}


async def authorized_coordinator(
    db: AsyncSession, actor: WorkflowActor, user_id: uuid.UUID
):
    actor.require("coordinators.assignments.read")
    return found(
        await db.scalar(coordinator_accounts().where(User.id == user_id)),
        "Coordinator",
    )


@router.get(
    "/admin/coordinators/{user_id}/portfolio", response_model=ApiResponse[PortfolioRead]
)
async def coordinator_portfolio(
    user_id: uuid.UUID,
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    user = await authorized_coordinator(db, actor, user_id)
    portfolio = await portfolio_view(db, user, actor, settings)
    portfolio.can_view_account = await can_view_account(db, actor, user_id)
    return {"data": portfolio}


@router.get(
    "/admin/volunteers/{user_id}/event-experience",
    response_model=PaginatedApiResponse[EventExperience],
)
async def volunteer_event_experience(
    user_id: uuid.UUID,
    response: Response,
    kind: Literal["participated", "coordinated"] = "participated",
    search: str | None = Query(None, max_length=200),
    pagination: PaginationParams = Depends(pagination_params),
    actor: WorkflowActor = Depends(
        require_any_actor_permission("volunteers.read_all", "volunteers.read_scoped")
    ),
    db: AsyncSession = Depends(get_db),
):
    found(
        await db.scalar(
            authorized_volunteers(actor, read_only=True).where(User.id == user_id)
        ),
        "Volunteer",
    )
    rows, meta = await list_experience(db, actor, user_id, kind, pagination, search)
    response.headers["Cache-Control"] = "no-store"
    return PaginatedApiResponse(data=rows, meta=meta)


@router.get(
    "/admin/coordinators/{user_id}/event-experience",
    response_model=PaginatedApiResponse[EventExperience],
)
async def coordinator_event_experience(
    user_id: uuid.UUID,
    response: Response,
    kind: Literal["participated", "coordinated"] = "participated",
    search: str | None = Query(None, max_length=200),
    pagination: PaginationParams = Depends(pagination_params),
    actor: WorkflowActor = Depends(
        require_actor_permission("coordinators.assignments.read")
    ),
    db: AsyncSession = Depends(get_db),
):
    await authorized_coordinator(db, actor, user_id)
    rows, meta = await list_experience(db, actor, user_id, kind, pagination, search)
    response.headers["Cache-Control"] = "no-store"
    return PaginatedApiResponse(data=rows, meta=meta)
