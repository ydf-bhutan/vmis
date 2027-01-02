import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.db.session import get_db
from app.modules.coordinators.repositories.assignments import (
    area_assignments,
    assignment_history,
    coordinator_counts,
    coordinator_name,
    coordinator_profiles,
    directory_assignments,
    find_coordinators,
    organization_assignments,
    require_coordinator,
    scoped_cluster_coordinators,
)
from app.modules.coordinators.schemas.assignment import (
    AssignmentResponse,
    ReplacementAssignment,
)
from app.modules.coordinators.schemas.directory import (
    CoordinatorDetail,
    CoordinatorDirectoryAssignment,
    CoordinatorDirectoryEntry,
    CoordinatorSummary,
    ScopedClusterCoordinator,
)
from app.modules.coordinators.services import assignments as service
from app.modules.files.routers.dependencies import get_file_service
from app.modules.files.schemas.file import DownloadResponse
from app.modules.files.services.files import FileService
from app.modules.onboarding.services.common import (
    WorkflowActor,
    active_roles,
    found,
    require_actor_permission,
)
from app.modules.onboarding.services.review_policy import (
    get_programme_settings as get_settings,
)
from app.modules.service_hours.services.directory import directory_hours
from app.modules.users.models import User, UserProfile, UserStatus
from app.modules.users.services.avatars import avatar_download
from app.modules.users.services.related import with_related
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    pagination_params,
)
from app.shared.api_documentation import operation_description

router = APIRouter(prefix="/api/v1/admin", tags=["coordinator assignments"])


@router.get(
    "/coordinators",
    response_model=PaginatedApiResponse[CoordinatorDirectoryEntry],
    summary="GET admin/coordinators",
    description=operation_description("/api/v1/admin/coordinators", "GET"),
)
async def list_coordinators(
    assignment_type: Literal["ORGANIZATION", "ADMINISTRATIVE_AREA"] | None = None,
    organization_id: uuid.UUID | None = None,
    administrative_area_id: uuid.UUID | None = None,
    active: bool = True,
    search: str | None = Query(None, max_length=150),
    account_status: UserStatus | Literal["INACTIVE"] | None = None,
    actor: WorkflowActor = Depends(
        require_actor_permission("coordinators.assignments.read")
    ),
    db: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
):
    actor.require("coordinators.assignments.read")
    rows, meta = await find_coordinators(
        assignment_type,
        organization_id,
        administrative_area_id,
        active,
        search,
        account_status,
        db,
        pagination,
    )
    hours = (
        await directory_hours(db, [user.id for user in rows])
        if "hours.read_others" in actor.permissions
        else {}
    )
    profiles = await coordinator_profiles(db, rows)
    assignments = await directory_assignments(
        db,
        [user.id for user in rows],
        active=active,
        assignment_type=assignment_type,
        organization_id=organization_id,
        administrative_area_id=administrative_area_id,
    )
    return {
        "data": [
            CoordinatorDirectoryEntry.model_validate(u).model_copy(
                update={
                    "assignments": [
                        CoordinatorDirectoryAssignment.model_validate(row)
                        for row in assignments.get(u.id, [])
                    ],
                    "full_name": coordinator_name(profiles.get(u.id)),
                    "account_status": u.status.value,
                    "verified_volunteer_hours": hours[u.id][0]
                    if u.id in hours
                    else None,
                    "verified_coordinator_hours": hours[u.id][1]
                    if u.id in hours
                    else None,
                    "avatar_file_id": profiles[u.id].profile_image_file_id
                    if u.id in profiles
                    else None,
                }
            )
            for u in rows
        ],
        "meta": meta,
    }


@router.get(
    "/coordinators/summary",
    response_model=ApiResponse[dict[str, int]],
    summary="Count coordinators by type, and those with an inactive account",
)
async def coordinator_summary(
    active: bool = True,
    actor: WorkflowActor = Depends(
        require_actor_permission("coordinators.assignments.read")
    ),
    db: AsyncSession = Depends(get_db),
):
    return {"data": await coordinator_counts(active, db)}


@router.get(
    "/coordinators/scoped",
    response_model=PaginatedApiResponse[ScopedClusterCoordinator],
    summary="List current Cluster Coordinators in assigned Dzongkhags",
)
async def list_scoped_cluster_coordinators(
    search: str | None = Query(None, max_length=150),
    actor: WorkflowActor = Depends(
        require_actor_permission("coordinators.assignments.read_scoped")
    ),
    db: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
):
    rows, meta = await scoped_cluster_coordinators(
        db, pagination, viewer_id=actor.user_id, search=search
    )
    hours = (
        await directory_hours(db, [row["user_id"] for row in rows])
        if "hours.read_others" in actor.permissions
        else {}
    )
    return {
        "data": [
            ScopedClusterCoordinator.model_validate(
                {
                    **{key: value for key, value in row.items() if key != "user_id"},
                    "verified_volunteer_hours": hours[row["user_id"]][0]
                    if row["user_id"] in hours
                    else None,
                    "verified_coordinator_hours": hours[row["user_id"]][1]
                    if row["user_id"] in hours
                    else None,
                }
            )
            for row in rows
        ],
        "meta": meta,
    }


@router.get(
    "/coordinators/{user_id}",
    response_model=ApiResponse[CoordinatorDetail],
    summary="GET admin/coordinators/{user_id}",
    description=operation_description("/api/v1/admin/coordinators/{user_id}", "GET"),
)
async def coordinator(
    user_id: uuid.UUID,
    actor: WorkflowActor = Depends(
        require_actor_permission("coordinators.assignments.read")
    ),
    db: AsyncSession = Depends(get_db),
):
    actor.require("coordinators.assignments.read")
    user = found(await db.get(User, user_id), "User")
    orgs, areas = await assignment_history(user_id, db)
    profile = await db.get(UserProfile, user_id)
    return {
        "data": CoordinatorDetail(
            user=CoordinatorSummary.model_validate(user).model_copy(
                update={
                    "full_name": coordinator_name(profile),
                    "account_status": user.status.value,
                    "avatar_file_id": profile.profile_image_file_id
                    if profile
                    else None,
                }
            ),
            roles=sorted(await active_roles(db, user_id)),
            organization_assignments=await with_related(
                db, AssignmentResponse, orgs.all()
            ),
            administrative_area_assignments=await with_related(
                db, AssignmentResponse, areas.all()
            ),
        )
    }


@router.get(
    "/organizations/{organization_id}/coordinators",
    response_model=PaginatedApiResponse[AssignmentResponse],
    summary="GET admin/organizations/{organization_id}/coordinators",
    description=operation_description(
        "/api/v1/admin/organizations/{organization_id}/coordinators", "GET"
    ),
)
async def organization_coordinators(
    organization_id: uuid.UUID,
    actor: WorkflowActor = Depends(
        require_actor_permission("coordinators.assignments.read")
    ),
    db: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
):
    actor.require("coordinators.assignments.read")
    rows, meta = await organization_assignments(organization_id, db, pagination)
    return {
        "data": await with_related(db, AssignmentResponse, rows),
        "meta": meta,
    }


@router.get(
    "/administrative-areas/{area_id}/coordinators",
    response_model=PaginatedApiResponse[AssignmentResponse],
    summary="GET admin/administrative-areas/{area_id}/coordinators",
    description=operation_description(
        "/api/v1/admin/administrative-areas/{area_id}/coordinators", "GET"
    ),
)
async def area_coordinators(
    area_id: uuid.UUID,
    actor: WorkflowActor = Depends(
        require_actor_permission("coordinators.assignments.read")
    ),
    db: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
):
    actor.require("coordinators.assignments.read")
    rows, meta = await area_assignments(area_id, db, pagination)
    return {
        "data": await with_related(db, AssignmentResponse, rows),
        "meta": meta,
    }


@router.post(
    "/organizations/{organization_id}/coordinators/{user_id}/assign",
    response_model=ApiResponse[AssignmentResponse],
    summary="POST admin/organizations/{organization_id}/coordinators/{user_id}/assign",
    description=operation_description(
        "/api/v1/admin/organizations/{organization_id}/coordinators/{user_id}/assign",
        "POST",
    ),
)
async def manual_organization(
    organization_id: uuid.UUID,
    user_id: uuid.UUID,
    actor: WorkflowActor = Depends(
        require_actor_permission("coordinators.assignments.manage")
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    return {
        "data": await service.manual_assign(
            db,
            actor,
            settings,
            user_id,
            organization_id,
            area=False,
        )
    }


@router.post(
    "/administrative-areas/{area_id}/coordinators/{user_id}/assign",
    response_model=ApiResponse[AssignmentResponse],
    summary="POST admin/administrative-areas/{area_id}/coordinators/{user_id}/assign",
    description=operation_description(
        "/api/v1/admin/administrative-areas/{area_id}/coordinators/{user_id}/assign",
        "POST",
    ),
)
async def manual_area(
    area_id: uuid.UUID,
    user_id: uuid.UUID,
    actor: WorkflowActor = Depends(
        require_actor_permission("coordinators.assignments.manage")
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    return {
        "data": await service.manual_assign(
            db, actor, settings, user_id, area_id, area=True
        )
    }


@router.post(
    "/{kind}-coordinator-assignments/{assignment_id}/replace",
    response_model=ApiResponse[AssignmentResponse],
)
async def replace_assignment(
    kind: Literal["organization", "administrative-area"],
    assignment_id: uuid.UUID,
    data: ReplacementAssignment,
    actor: WorkflowActor = Depends(
        require_actor_permission("coordinators.assignments.manage")
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    return {
        "data": await service.replace(
            db,
            actor,
            settings,
            assignment_id,
            data.user_id,
            area=kind == "administrative-area",
        )
    }


@router.post(
    "/organization-coordinator-assignments/{assignment_id}/deactivate",
    response_model=ApiResponse[AssignmentResponse],
    summary="POST admin/organization-coordinator-assignments/{assignment_id}/deactivate",
    description=operation_description(
        "/api/v1/admin/organization-coordinator-assignments/{assignment_id}/deactivate",
        "POST",
    ),
)
async def deactivate_organization(
    assignment_id: uuid.UUID,
    actor: WorkflowActor = Depends(
        require_actor_permission("coordinators.assignments.manage")
    ),
    db: AsyncSession = Depends(get_db),
):
    return {"data": await service.deactivate(db, actor, assignment_id, area=False)}


@router.post(
    "/administrative-area-coordinator-assignments/{assignment_id}/deactivate",
    response_model=ApiResponse[AssignmentResponse],
    summary="POST admin/administrative-area-coordinator-assignments/{assignment_id}/deactivate",
    description=operation_description(
        "/api/v1/admin/administrative-area-coordinator-assignments/{assignment_id}/deactivate",
        "POST",
    ),
)
async def deactivate_area(
    assignment_id: uuid.UUID,
    actor: WorkflowActor = Depends(
        require_actor_permission("coordinators.assignments.manage")
    ),
    db: AsyncSession = Depends(get_db),
):
    return {"data": await service.deactivate(db, actor, assignment_id, area=True)}


@router.get(
    "/coordinators/{user_id}/avatar-url",
    response_model=ApiResponse[DownloadResponse | None],
)
async def coordinator_avatar(
    user_id: uuid.UUID,
    response: Response,
    actor: WorkflowActor = Depends(
        require_actor_permission("coordinators.assignments.read")
    ),
    db: AsyncSession = Depends(get_db),
    files: FileService = Depends(get_file_service),
):
    await require_coordinator(user_id, db)
    response.headers["Cache-Control"] = "no-store"
    return {"data": await avatar_download(files, actor, user_id=user_id)}
