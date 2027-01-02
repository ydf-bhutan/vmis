import uuid
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.db.session import get_db
from app.modules.coordinators.services.scope import authorized_volunteers as authorized
from app.modules.files.routers.dependencies import get_file_service
from app.modules.files.schemas.file import DownloadResponse
from app.modules.files.services.files import FileService
from app.modules.onboarding.services.common import (
    WorkflowActor,
    require_any_actor_permission,
)
from app.modules.onboarding.services.review_policy import (
    get_programme_settings as get_settings,
)
from app.modules.service_hours.services.directory import directory_hours
from app.modules.users.models import User, UserStatus
from app.modules.users.services.avatars import avatar_download
from app.modules.volunteers.repositories.directory import (
    MissingDetail,
    directory_locations,
    directory_organizations,
    directory_profiles,
    search_volunteers,
    volunteer_counts,
)
from app.modules.volunteers.repositories.person_filters import validate_person_filters
from app.modules.volunteers.repositories.profiles import profile_with_programme
from app.modules.volunteers.schemas.directory import (
    VolunteerDirectoryDetail,
    VolunteerDirectoryEntry,
)
from app.modules.volunteers.schemas.profile import (
    PersonalProfileResponse,
    VolunteerProfileResponse,
)
from app.modules.volunteers.services.eligibility import calculate
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    pagination_params,
)
from app.shared.api_documentation import operation_description

router = APIRouter(prefix="/api/v1", tags=["Scoped Volunteer directory"])


@router.get(
    "/coordinator/volunteers",
    response_model=PaginatedApiResponse[VolunteerDirectoryEntry],
    summary="GET coordinator/volunteers",
    description=operation_description("/api/v1/coordinator/volunteers", "GET"),
)
@router.get(
    "/admin/volunteers",
    response_model=PaginatedApiResponse[VolunteerDirectoryEntry],
    summary="GET admin/volunteers",
    description=operation_description("/api/v1/admin/volunteers", "GET"),
)
async def directory(
    search: str | None = Query(None, max_length=150),
    organization_id: uuid.UUID | None = None,
    account_status: UserStatus | Literal["INACTIVE"] | None = None,
    missing: MissingDetail | None = None,
    location_id: uuid.UUID | None = None,
    qualification_id: uuid.UUID | None = None,
    skill_id: uuid.UUID | None = None,
    min_age: Annotated[int | None, Query(ge=0, le=120)] = None,
    max_age: Annotated[int | None, Query(ge=0, le=120)] = None,
    min_hours: Annotated[
        Decimal | None, Query(ge=0, le=1000000, decimal_places=2)
    ] = None,
    max_hours: Annotated[
        Decimal | None, Query(ge=0, le=1000000, decimal_places=2)
    ] = None,
    actor: WorkflowActor = Depends(
        require_any_actor_permission("volunteers.read_all", "volunteers.read_scoped")
    ),
    db: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
):
    validate_person_filters(
        actor,
        min_age=min_age,
        max_age=max_age,
        min_hours=min_hours,
        max_hours=max_hours,
    )
    rows, meta = await search_volunteers(
        search,
        organization_id,
        account_status,
        missing,
        location_id,
        qualification_id,
        skill_id,
        min_age,
        max_age,
        min_hours,
        max_hours,
        actor,
        db,
        pagination,
    )
    ids = [u.id for u in rows]
    hours = (
        await directory_hours(db, ids)
        if "hours.read_others" in actor.permissions
        else {}
    )
    profiles = await directory_profiles(db, ids)
    organizations = await directory_organizations(db, ids, preferred_id=organization_id)
    locations = await directory_locations(db, list(profiles.values()))
    return {
        "data": [
            VolunteerDirectoryEntry(
                user_id=u.id,
                full_name=profiles[u.id].full_name if u.id in profiles else None,
                avatar_file_id=profiles[u.id].profile_image_file_id
                if u.id in profiles
                else None,
                username=u.username,
                first_name=profiles[u.id].first_name if u.id in profiles else None,
                last_name=profiles[u.id].last_name if u.id in profiles else None,
                account_status=u.status.value,
                verified_volunteer_hours=hours[u.id][0] if u.id in hours else None,
                verified_coordinator_hours=hours[u.id][1] if u.id in hours else None,
                organization_name=organizations.get(u.id),
                location_name=locations.get(u.id),
            )
            for u in rows
        ],
        "meta": meta,
    }


@router.get(
    "/coordinator/volunteers/summary",
    response_model=ApiResponse[dict[str, int]],
    summary="Count volunteers by account status and missing details",
)
@router.get(
    "/admin/volunteers/summary",
    response_model=ApiResponse[dict[str, int]],
    summary="Count volunteers by account status and missing details",
)
async def directory_summary(
    actor: WorkflowActor = Depends(
        require_any_actor_permission("volunteers.read_all", "volunteers.read_scoped")
    ),
    db: AsyncSession = Depends(get_db),
):
    return {"data": await volunteer_counts(actor, db)}


@router.get(
    "/coordinator/volunteers/{user_id}",
    response_model=ApiResponse[VolunteerDirectoryDetail],
    summary="GET coordinator/volunteers/{user_id}",
    description=operation_description(
        "/api/v1/coordinator/volunteers/{user_id}", "GET"
    ),
)
@router.get(
    "/admin/volunteers/{user_id}",
    response_model=ApiResponse[VolunteerDirectoryDetail],
    summary="GET admin/volunteers/{user_id}",
    description=operation_description("/api/v1/admin/volunteers/{user_id}", "GET"),
)
async def detail(
    user_id: uuid.UUID,
    actor: WorkflowActor = Depends(
        require_any_actor_permission("volunteers.read_all", "volunteers.read_scoped")
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    user = await db.scalar(authorized(actor, read_only=True).where(User.id == user_id))
    if user is None:
        raise HTTPException(
            403,
            "This user is outside your authorized scope or has not enrolled as a volunteer",
        )
    profile = await profile_with_programme(db, user_id)
    return {
        "data": VolunteerDirectoryDetail(
            user_id=user.id,
            full_name=profile.full_name if profile else None,
            avatar_file_id=profile.profile_image_file_id if profile else None,
            username=user.username,
            first_name=profile.first_name if profile else None,
            last_name=profile.last_name if profile else None,
            account_status=user.status.value,
            profile=PersonalProfileResponse.model_validate(profile)
            if profile
            else None,
            volunteering=VolunteerProfileResponse.model_validate(profile)
            if profile and profile.programme_id is not None
            else None,
            eligibility=await calculate(db, settings, user_id),
        )
    }


@router.get(
    "/coordinator/volunteers/{user_id}/avatar-url",
    response_model=ApiResponse[DownloadResponse | None],
)
@router.get(
    "/admin/volunteers/{user_id}/avatar-url",
    response_model=ApiResponse[DownloadResponse | None],
)
async def volunteer_avatar(
    user_id: uuid.UUID,
    response: Response,
    actor: WorkflowActor = Depends(
        require_any_actor_permission("volunteers.read_all", "volunteers.read_scoped")
    ),
    db: AsyncSession = Depends(get_db),
    files: FileService = Depends(get_file_service),
):
    if (
        await db.scalar(authorized(actor, read_only=True).where(User.id == user_id))
        is None
    ):
        raise HTTPException(
            403,
            "This user is outside your authorized scope or has not enrolled as a volunteer",
        )
    response.headers["Cache-Control"] = "no-store"
    return {"data": await avatar_download(files, actor, user_id=user_id)}
