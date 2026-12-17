import uuid
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select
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
from app.modules.users.models import User
from app.shared.responses import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    pagination_params,
)

from . import repositories as repo
from . import services as service
from .models import PublicCoordinatorProfile as Profile
from .models import PublicCoordinatorRevision as Revision
from .policy import MANAGE, READ
from .schemas import (
    ContentInput,
    ProfileRead,
    ProfileSummaryRead,
    PublicProfileRead,
    ReviewInput,
    ReviewStatus,
    VersionInput,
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
    published_rows = await db.execute(
        select(Profile, Revision)
        .join(User, User.id == Profile.user_id)
        .join(Revision, Revision.id == Profile.published_revision_id)
        .where(Profile.user_id.in_(user_ids), repo.eligible(), repo.publicly_listed())
    )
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
    user_ids = list(
        await db.scalars(
            select(User.id)
            .join(Profile, Profile.user_id == User.id)
            .where(repo.eligible(), repo.publicly_listed())
        )
    )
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
    async with mutation(db):
        # Publication/eligibility are checked again for the image, never just for the JSON.
        public_user = (
            select(User.id)
            .join(Profile, Profile.user_id == User.id)
            .where(
                Profile.public_id == profile_id, repo.eligible(), repo.publicly_listed()
            )
        )
        user_id = await db.scalar(public_user.with_for_update(of=User))
        if user_id is None or await db.scalar(public_user) is None:
            raise HTTPException(404, "Public portrait not found")
        profile = await db.get(Profile, user_id)
        if profile is None or profile.published_revision_id is None:
            raise HTTPException(404, "Public portrait not found")
        published = await db.get(Revision, profile.published_revision_id)
        if (
            published is None
            or published.portrait_file_id is None
            or (revision is not None and published.number != revision)
        ):
            raise HTTPException(404, "Public portrait not found")

        async def authorized(file):
            return (
                file.id == published.portrait_file_id
                and file.purpose == "COORDINATOR_PUBLIC_PORTRAIT"
                and file.deleted_at is None
            )

        download = await files.create_domain_download_url(
            published.portrait_file_id, actor=None, authorize=authorized, preview=True
        )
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
