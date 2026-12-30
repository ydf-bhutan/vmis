import uuid
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.db.session import get_db
from app.modules.coordinators.models import (
    AdministrativeAreaCoordinatorAssignment as ACA,
)
from app.modules.coordinators.models import OrganizationCoordinatorAssignment as OCA
from app.modules.coordinators.repositories import (
    directory_assignments,
    scoped_cluster_coordinators,
)
from app.modules.coordinators.schemas import (
    AssignmentResponse,
    CoordinatorDetail,
    CoordinatorDirectoryAssignment,
    CoordinatorDirectoryEntry,
    CoordinatorSummary,
    ReplacementAssignment,
    ScopedClusterCoordinator,
)
from app.modules.coordinators.services import assignments as service
from app.modules.files.routers.dependencies import get_file_service
from app.modules.files.schemas import DownloadResponse
from app.modules.files.services.files import FileService
from app.modules.onboarding.documentation import operation_description
from app.modules.onboarding.services.common import (
    WorkflowActor,
    active_roles,
    found,
    require_actor_permission,
)
from app.modules.onboarding.services.review_policy import (
    get_programme_settings as get_settings,
)
from app.modules.service_hours.directory import directory_hours
from app.modules.users.models import User, UserProfile, UserStatus
from app.modules.users.repositories.users import display_name
from app.modules.users.services.avatars import avatar_download
from app.modules.users.services.related import with_related
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    paginate_statement,
    pagination_params,
)

router = APIRouter(prefix="/api/v1/admin", tags=["coordinator assignments"])


def coordinator_name(profile: UserProfile | None) -> str | None:
    if profile is None:
        return None
    parts = [
        part.strip()
        for part in (profile.first_name, profile.last_name)
        if part and part.strip()
    ]
    return " ".join(parts) or (profile.full_name or "").strip() or None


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
    account_status: UserStatus | None = None,
    actor: WorkflowActor = Depends(
        require_actor_permission("coordinators.assignments.read")
    ),
    db: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
):
    actor.require("coordinators.assignments.read")
    org = select(OCA.id).where(OCA.user_id == User.id, OCA.is_active == active)
    area = select(ACA.id).where(ACA.user_id == User.id, ACA.is_active == active)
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
    if account_status:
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
    hours = (
        await directory_hours(db, [user.id for user in rows])
        if "hours.read_others" in actor.permissions
        else {}
    )
    profiles = {
        p.user_id: p
        for p in await db.scalars(
            select(UserProfile).where(UserProfile.user_id.in_([u.id for u in rows]))
        )
    }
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
    rows, meta = await paginate_statement(
        db,
        select(OCA)
        .where(OCA.organization_id == organization_id)
        .order_by(OCA.started_at.desc(), OCA.id),
        pagination,
    )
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
    rows, meta = await paginate_statement(
        db,
        select(ACA)
        .where(ACA.administrative_area_id == area_id)
        .order_by(ACA.started_at.desc(), ACA.id),
        pagination,
    )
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
    response.headers["Cache-Control"] = "no-store"
    return {"data": await avatar_download(files, actor, user_id=user_id)}
