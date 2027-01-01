import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.db.session import get_db
from app.modules.files.routers.dependencies import get_file_service
from app.modules.files.schemas.file import DownloadResponse
from app.modules.files.services import FileService
from app.modules.onboarding.services.common import (
    WorkflowActor,
    get_actor,
    require_actor_permission,
)
from app.modules.onboarding.services.review_policy import (
    get_programme_settings as get_settings,
)
from app.modules.organizations.repositories.memberships import (
    coordinator_areas,
    find_own_memberships,
    find_own_organizations,
    find_scoped_memberships,
    scoped_membership_counts,
)
from app.modules.organizations.schemas.membership import (
    MembershipCreate,
    MembershipResponse,
    OwnMembershipResponse,
)
from app.modules.organizations.schemas.membership_review import (
    MembershipDecision,
    MembershipReason,
    MembershipReviewDetail,
    MembershipSummary,
    MembershipVersion,
    OwnCoordinatorArea,
    OwnerMembershipDetail,
    OwnOrganizationEntry,
)
from app.modules.organizations.services import membership_views
from app.modules.organizations.services import memberships as service
from app.modules.users.services.avatars import avatar_download
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    pagination_params,
)
from app.shared.api_documentation import operation_description

router = APIRouter(prefix="/api/v1", tags=["organization memberships"])


@router.get(
    "/me/coordinator-areas", response_model=PaginatedApiResponse[OwnCoordinatorArea]
)
async def own_coordinator_areas(
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
):

    actor.require("profile.read")
    rows, meta = await coordinator_areas(actor, db, pagination)
    return {"data": [{"id": row.id, "name": row.name} for row in rows], "meta": meta}


@router.get(
    "/me/organizations", response_model=PaginatedApiResponse[OwnOrganizationEntry]
)
async def own_organizations(
    search: str | None = Query(None, max_length=255),
    status: str | None = Query(None, max_length=20),
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
):
    actor.require("profile.read")
    rows, by_org, coordinated_ids, meta = await find_own_organizations(
        search, status, actor, db, pagination
    )
    may_read = bool(
        {"organizations.read", "organizations.read_scoped"} & actor.permissions
    )
    return {
        "data": [
            {
                "organization_id": row.id,
                "organization_name": row.name,
                "logo_file_id": row.logo_file_id,
                "membership": OwnMembershipResponse.model_validate(
                    {
                        **MembershipResponse.model_validate(
                            by_org[row.id]
                        ).model_dump(),
                        "organization_name": row.name,
                    }
                )
                if row.id in by_org
                else None,
                "coordinator": row.id in coordinated_ids,
                "can_manage": may_read and row.id in coordinated_ids,
            }
            for row in rows
        ],
        "meta": meta,
    }


@router.get(
    "/me/organization-memberships",
    response_model=PaginatedApiResponse[OwnMembershipResponse],
    summary="GET me/organization-memberships",
    description=operation_description("/api/v1/me/organization-memberships", "GET"),
)
async def own(
    current: bool | None = None,
    status: Literal[
        "PENDING",
        "REVISION_REQUIRED",
        "REJECTED",
        "ACTIVE",
        "INACTIVE",
        "LEFT",
        "REMOVED",
    ]
    | None = None,
    search: str | None = Query(None, max_length=255),
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
):
    actor.require("profile.read")
    rows, names, meta = await find_own_memberships(
        current, status, search, actor, db, pagination
    )
    return {
        "data": [
            OwnMembershipResponse.model_validate(
                {
                    **MembershipResponse.model_validate(row).model_dump(),
                    "organization_name": names[row.organization_id],
                }
            )
            for row in rows
        ],
        "meta": meta,
    }


@router.post(
    "/me/organization-memberships",
    status_code=201,
    response_model=ApiResponse[MembershipResponse],
    summary="POST me/organization-memberships",
    description=operation_description("/api/v1/me/organization-memberships", "POST"),
)
async def submit(
    data: MembershipCreate,
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    return {"data": await service.submit(db, actor, settings, data)}


@router.post(
    "/me/organization-memberships/{membership_id}/make-primary",
    response_model=ApiResponse[MembershipResponse],
    summary="POST me/organization-memberships/{membership_id}/make-primary",
    description=operation_description(
        "/api/v1/me/organization-memberships/{membership_id}/make-primary", "POST"
    ),
)
async def primary(
    membership_id: uuid.UUID,
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
):
    return {"data": await service.owner_action(db, actor, membership_id, True)}


@router.post(
    "/me/organization-memberships/{membership_id}/leave",
    response_model=ApiResponse[MembershipResponse],
    summary="POST me/organization-memberships/{membership_id}/leave",
    description=operation_description(
        "/api/v1/me/organization-memberships/{membership_id}/leave", "POST"
    ),
)
async def leave(
    membership_id: uuid.UUID,
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
):
    return {"data": await service.owner_action(db, actor, membership_id, False)}


@router.get(
    "/coordinator/organization-memberships/pending",
    response_model=PaginatedApiResponse[MembershipSummary],
    summary="GET coordinator/organization-memberships/pending",
    description=operation_description(
        "/api/v1/coordinator/organization-memberships/pending", "GET"
    ),
)
@router.get(
    "/coordinator/organization-memberships",
    response_model=PaginatedApiResponse[MembershipSummary],
    summary="GET coordinator/organization-memberships",
    description=operation_description(
        "/api/v1/coordinator/organization-memberships", "GET"
    ),
)
async def scoped(
    organization_id: uuid.UUID | None = None,
    search: str | None = Query(None, max_length=150),
    status: Literal[
        "PENDING",
        "REVISION_REQUIRED",
        "REJECTED",
        "ACTIVE",
        "INACTIVE",
        "LEFT",
        "REMOVED",
    ] = "PENDING",
    actor: WorkflowActor = Depends(
        require_actor_permission("organizations.memberships.read_scoped")
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
    pagination: PaginationParams = Depends(pagination_params),
):
    actor.require("organizations.memberships.read_scoped")
    rows, meta = await find_scoped_memberships(
        organization_id, search, status, actor, db, settings, pagination
    )
    return {"data": await membership_views.summaries(db, rows), "meta": meta}


@router.get(
    "/coordinator/organization-memberships/summary",
    response_model=ApiResponse[dict[str, int]],
    summary="GET coordinator/organization-memberships/summary",
    description=operation_description(
        "/api/v1/coordinator/organization-memberships/summary", "GET"
    ),
)
async def scoped_summary(
    organization_id: uuid.UUID | None = None,
    actor: WorkflowActor = Depends(
        require_actor_permission("organizations.memberships.read_scoped")
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    actor.require("organizations.memberships.read_scoped")
    return {
        "data": await scoped_membership_counts(organization_id, actor, db, settings)
    }


@router.post(
    "/coordinator/organization-memberships/{membership_id}/remove",
    response_model=ApiResponse[MembershipResponse],
)
async def remove_member(
    membership_id: uuid.UUID,
    data: MembershipReason,
    actor: WorkflowActor = Depends(
        require_actor_permission("organizations.memberships.review")
    ),
    db: AsyncSession = Depends(get_db),
):
    return {
        "data": await service.remove_member(
            db, actor, membership_id, data.comment, data.version
        )
    }


@router.post(
    "/coordinator/organization-memberships/{membership_id}/approve",
    response_model=ApiResponse[MembershipResponse],
    summary="POST coordinator/organization-memberships/{membership_id}/approve",
    description=operation_description(
        "/api/v1/coordinator/organization-memberships/{membership_id}/approve", "POST"
    ),
)
async def approve(
    membership_id: uuid.UUID,
    data: MembershipDecision,
    actor: WorkflowActor = Depends(
        require_actor_permission("organizations.memberships.review")
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    return {
        "data": await service.review(
            db, actor, settings, membership_id, "ACTIVE", data.comment, data.version
        )
    }


@router.post(
    "/coordinator/organization-memberships/{membership_id}/reject",
    response_model=ApiResponse[MembershipResponse],
    summary="POST coordinator/organization-memberships/{membership_id}/reject",
    description=operation_description(
        "/api/v1/coordinator/organization-memberships/{membership_id}/reject", "POST"
    ),
)
async def reject(
    membership_id: uuid.UUID,
    data: MembershipReason,
    actor: WorkflowActor = Depends(
        require_actor_permission("organizations.memberships.review")
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    return {
        "data": await service.review(
            db, actor, settings, membership_id, "REJECTED", data.comment, data.version
        )
    }


@router.get(
    "/coordinator/organization-memberships/{membership_id}",
    response_model=ApiResponse[MembershipReviewDetail],
)
async def review_detail(
    membership_id: uuid.UUID,
    actor: WorkflowActor = Depends(
        require_actor_permission("organizations.memberships.read_scoped")
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    return {
        "data": await membership_views.reviewer_detail(
            db, actor, settings, membership_id
        )
    }


@router.get(
    "/me/organization-memberships/{membership_id}",
    response_model=ApiResponse[OwnerMembershipDetail],
)
async def own_detail(
    membership_id: uuid.UUID,
    actor: WorkflowActor = Depends(require_actor_permission("profile.read")),
    db: AsyncSession = Depends(get_db),
):
    return {"data": await membership_views.owner_detail(db, actor, membership_id)}


@router.post(
    "/coordinator/organization-memberships/{membership_id}/request-revision",
    response_model=ApiResponse[MembershipResponse],
)
async def request_revision(
    membership_id: uuid.UUID,
    data: MembershipReason,
    actor: WorkflowActor = Depends(
        require_actor_permission("organizations.memberships.review")
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    return {
        "data": await service.review(
            db,
            actor,
            settings,
            membership_id,
            "REVISION_REQUIRED",
            data.comment,
            data.version,
        )
    }


@router.post(
    "/me/organization-memberships/{membership_id}/resubmit",
    response_model=ApiResponse[MembershipResponse],
)
async def resubmit(
    membership_id: uuid.UUID,
    data: MembershipVersion,
    actor: WorkflowActor = Depends(require_actor_permission("profile.update")),
    db: AsyncSession = Depends(get_db),
):
    return {"data": await service.resubmit(db, actor, membership_id, data.version)}


@router.get(
    "/coordinator/organization-memberships/{membership_id}/avatar-url",
    response_model=ApiResponse[DownloadResponse | None],
)
async def review_avatar(
    membership_id: uuid.UUID,
    actor: WorkflowActor = Depends(
        require_actor_permission("organizations.memberships.read_scoped")
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
    files: FileService = Depends(get_file_service),
):
    row = await membership_views.reviewer_record(db, actor, settings, membership_id)
    return {
        "data": await avatar_download(files, actor, user_id=row.user_id)
        if row.user_id
        else None
    }
