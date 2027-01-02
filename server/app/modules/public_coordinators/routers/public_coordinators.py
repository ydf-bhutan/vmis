import uuid
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.files.routers.dependencies import get_file_service
from app.modules.files.services import FileService
from app.modules.onboarding.services.common import (
    WorkflowActor,
    get_actor,
    mutation,
    require_actor_permission,
)
from app.modules.public_coordinators.models import PublicCoordinatorRevision as Revision
from app.modules.public_coordinators.repositories import public_coordinators as repo
from app.modules.public_coordinators.repositories.public_coordinators import (
    listed_user_ids,
    published_profiles,
)
from app.modules.public_coordinators.schemas.public_coordinator import (
    ContentInput,
    ProfileRead,
    ProfileSummaryRead,
    PublicProfileRead,
    ReviewInput,
    ReviewStatus,
    VersionInput,
)
from app.modules.public_coordinators.services import public_coordinators as service
from app.modules.public_coordinators.services.policy import MANAGE, READ
from app.modules.public_coordinators.services.portraits import portrait_download
from app.shared.responses import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    pagination_params,
)

router = APIRouter(prefix="/api/v1", tags=["public coordinator directory"])


def no_store(response: Response):
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"


@router.get(
    "/public/coordinators", response_model=PaginatedApiResponse[PublicProfileRead]
)
async def directory(
    response: Response,
    search: str | None = Query(None, max_length=150),
    dzongkhag: str | None = Query(None, max_length=200),
    organization: str | None = Query(None, max_length=255),
    pagination: PaginationParams = Depends(pagination_params),
    db: AsyncSession = Depends(get_db),
):
    no_store(response)
    users, meta = await repo.list_users(
        db,
        pagination,
        public=True,
        search=search,
        dzongkhag=dzongkhag,
        organization=organization,
    )
    user_ids = [user.id for user in users]
    assignments = await repo.assignments_for_users(db, user_ids)
    published_rows = await published_profiles(db, user_ids)
    publications = {
        profile.user_id: (profile, revision) for profile, revision in published_rows
    }
    return {
        "data": [
            service.public_read(name, *publications[user.id], assignments[user.id])
            for user in users
            if user.id in publications
            and assignments[user.id]
            and (name := service.display_name(user))
        ],
        "meta": meta,
    }


@router.get("/public/coordinators/options")
async def options(response: Response, db: AsyncSession = Depends(get_db)):
    no_store(response)
    user_ids = await listed_user_ids(db)
    areas, organizations = set(), set()
    for assignments in (await repo.assignments_for_users(db, user_ids)).values():
        for assignment in assignments:
            if assignment.dzongkhag:
                areas.add(assignment.dzongkhag)
            if assignment.organization:
                organizations.add(assignment.organization)
    return ApiResponse(
        data={"dzongkhags": sorted(areas), "organizations": sorted(organizations)}
    )


@router.get(
    "/admin/public-coordinators",
    response_model=PaginatedApiResponse[ProfileSummaryRead],
)
async def admin_list(
    response: Response,
    search: str | None = Query(None, max_length=150),
    visibility: Literal["PUBLISHED", "NOT_PUBLISHED"] | None = None,
    review_status: ReviewStatus | None = None,
    kind: Literal["ORGANIZATION", "ADMINISTRATIVE_AREA"] | None = None,
    actor: WorkflowActor = Depends(require_actor_permission(READ)),
    db: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
):
    no_store(response)
    users, meta = await repo.list_users(
        db,
        pagination,
        search=search,
        visibility=visibility,
        review_status=review_status,
        kind=kind,
    )
    return {"data": await service.summaries(db, users), "meta": meta}


@router.get("/me/public-coordinator-eligibility")
async def eligibility(
    response: Response,
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
):
    no_store(response)
    return ApiResponse(
        data={"eligible": await repo.get_user(db, actor.user_id) is not None}
    )


@router.get("/me/public-coordinator-profile", response_model=ApiResponse[ProfileRead])
async def own(
    response: Response,
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
):
    no_store(response)
    return {"data": await service.detail(db, actor, actor.user_id)}


@router.get(
    "/admin/public-coordinators/{user_id}", response_model=ApiResponse[ProfileRead]
)
async def admin_detail(
    user_id: uuid.UUID,
    response: Response,
    actor: WorkflowActor = Depends(require_actor_permission(READ)),
    db: AsyncSession = Depends(get_db),
):
    no_store(response)
    return {"data": await service.detail(db, actor, user_id, admin=True)}


@router.put("/me/public-coordinator-profile", response_model=ApiResponse[ProfileRead])
async def own_save(
    data: ContentInput,
    response: Response,
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
    files: FileService = Depends(get_file_service),
):
    no_store(response)
    return {"data": await service.save(db, files, actor, actor.user_id, data)}


@router.put(
    "/admin/public-coordinators/{user_id}", response_model=ApiResponse[ProfileRead]
)
async def admin_save(
    user_id: uuid.UUID,
    data: ContentInput,
    response: Response,
    actor: WorkflowActor = Depends(require_actor_permission(MANAGE)),
    db: AsyncSession = Depends(get_db),
    files: FileService = Depends(get_file_service),
):
    no_store(response)
    return {"data": await service.save(db, files, actor, user_id, data, admin=True)}


@router.post(
    "/me/public-coordinator-profile/{action}", response_model=ApiResponse[ProfileRead]
)
async def own_action(
    action: Literal["submit", "hide"],
    data: VersionInput,
    response: Response,
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
):
    no_store(response)
    return {"data": await service.act(db, actor, actor.user_id, data.version, action)}


@router.post(
    "/admin/public-coordinators/{user_id}/review",
    response_model=ApiResponse[ProfileRead],
)
async def review(
    user_id: uuid.UUID,
    data: ReviewInput,
    response: Response,
    actor: WorkflowActor = Depends(require_actor_permission(MANAGE)),
    db: AsyncSession = Depends(get_db),
):
    no_store(response)
    return {
        "data": await service.act(
            db,
            actor,
            user_id,
            data.version,
            data.action,
            admin=True,
            feedback=data.feedback,
        )
    }


@router.post(
    "/admin/public-coordinators/{user_id}/{action}",
    response_model=ApiResponse[ProfileRead],
)
async def admin_action(
    user_id: uuid.UUID,
    action: Literal["submit", "hide", "publish"],
    data: VersionInput,
    response: Response,
    actor: WorkflowActor = Depends(require_actor_permission(MANAGE)),
    db: AsyncSession = Depends(get_db),
):
    """Submit, unpublish, or publish directly without a coordinator submission."""
    no_store(response)
    internal = "publish-direct" if action == "publish" else action
    return {
        "data": await service.act(
            db, actor, user_id, data.version, internal, admin=True
        )
    }


@router.get("/public/coordinators/{profile_id}/portrait")
async def public_portrait(
    profile_id: uuid.UUID,
    response: Response,
    revision: int | None = Query(None, ge=1),
    db: AsyncSession = Depends(get_db),
    files: FileService = Depends(get_file_service),
):
    no_store(response)
    download = await portrait_download(profile_id, revision, db, files)
    return ApiResponse(
        data={"download_url": download.download_url, "expires_at": download.expires_at}
    )


@router.get("/me/public-coordinator-profile/portraits/{revision_id}")
async def own_portrait(
    revision_id: uuid.UUID,
    response: Response,
    db: AsyncSession = Depends(get_db),
    actor: WorkflowActor = Depends(get_actor),
    files: FileService = Depends(get_file_service),
):
    no_store(response)
    return await preview_portrait(
        db, actor, actor.user_id, revision_id, files, admin=False
    )


@router.get("/admin/public-coordinators/{user_id}/portraits/{revision_id}")
async def admin_portrait(
    user_id: uuid.UUID,
    revision_id: uuid.UUID,
    response: Response,
    db: AsyncSession = Depends(get_db),
    actor: WorkflowActor = Depends(require_actor_permission(READ)),
    files: FileService = Depends(get_file_service),
):
    no_store(response)
    return await preview_portrait(db, actor, user_id, revision_id, files, admin=True)


async def preview_portrait(db, actor, user_id, revision_id, files, *, admin):
    service.authorize(actor, user_id, admin=admin)
    await service.require_user(db, user_id)
    revision = await db.get(Revision, revision_id)
    if revision is None or revision.user_id != user_id or not revision.portrait_file_id:
        raise HTTPException(404, "Portrait not found")
    async with mutation(db):

        async def authorized(file):
            return (
                file.id == revision.portrait_file_id
                and file.purpose == "COORDINATOR_PUBLIC_PORTRAIT"
                and file.deleted_at is None
            )

        download = await files.create_domain_download_url(
            revision.portrait_file_id, actor=actor, authorize=authorized, preview=True
        )
    return ApiResponse(
        data={"download_url": download.download_url, "expires_at": download.expires_at}
    )
