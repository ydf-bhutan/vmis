import uuid
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.db.session import get_db
from app.modules.coordinators.services.scope import authorized_volunteers as authorized
from app.modules.coordinators.services.scope import managed_organization_scope
from app.modules.files.routers.dependencies import get_file_service
from app.modules.files.schemas import DownloadResponse
from app.modules.files.services.files import FileService
from app.modules.locations.models import Location
from app.modules.onboarding.documentation import operation_description
from app.modules.onboarding.services.common import (
    WorkflowActor,
    require_any_actor_permission,
)
from app.modules.onboarding.services.review_policy import (
    get_programme_settings as get_settings,
)
from app.modules.organizations.models import Organization, OrganizationMembership
from app.modules.service_hours.directory import directory_hours
from app.modules.users.models import User, UserProfile, UserStatus
from app.modules.users.repositories.users import display_name
from app.modules.users.services.avatars import avatar_download
from app.modules.volunteers.repositories import profile_with_programme
from app.modules.volunteers.repositories.directory import (
    directory_locations,
    directory_organizations,
)
from app.modules.volunteers.repositories.person_filters import (
    apply_person_filters,
    validate_person_filters,
)
from app.modules.volunteers.schemas import (
    PersonalProfileResponse,
    VolunteerDirectoryDetail,
    VolunteerDirectoryEntry,
    VolunteerProfileResponse,
)
from app.modules.volunteers.services.eligibility import calculate
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    paginate_statement,
    pagination_params,
)
from app.shared.dates import business_today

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
    account_status: UserStatus | None = None,
    country_id: uuid.UUID | None = None,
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
    statement = authorized(actor, read_only=True).outerjoin(
        UserProfile, UserProfile.user_id == User.id
    )
    statement = apply_person_filters(
        statement,
        today=business_today(),
        qualification_id=qualification_id,
        skill_id=skill_id,
        min_age=min_age,
        max_age=max_age,
        min_hours=min_hours,
        max_hours=max_hours,
    )
    if account_status:
        statement = statement.where(User.status == account_status)
    if country_id:
        statement = statement.where(UserProfile.country_id == country_id)
    if location_id:
        descendants = (
            select(Location.id).where(Location.id == location_id).cte(recursive=True)
        )
        descendants = descendants.union(
            select(Location.id).join(
                descendants, Location.parent_id == descendants.c.id
            )
        )
        statement = statement.where(
            UserProfile.location_id.in_(select(descendants.c.id))
        )
    if organization_id:
        if "volunteers.read_all" not in actor.permissions and (
            await db.scalar(
                select(Organization.id).where(
                    Organization.id == organization_id,
                    managed_organization_scope(actor.user_id, read_only=True),
                )
            )
            is None
        ):
            raise HTTPException(404, "Organization / Institution not found")
        statement = statement.where(
            exists(
                select(OrganizationMembership.id).where(
                    OrganizationMembership.user_id == User.id,
                    OrganizationMembership.organization_id == organization_id,
                    OrganizationMembership.status == "ACTIVE",
                )
            )
        )
    if search:
        statement = statement.where(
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
        db, statement.order_by(func.lower(display_name()), User.id), pagination
    )
    ids = [u.id for u in rows]
    hours = (
        await directory_hours(db, ids)
        if "hours.read_others" in actor.permissions
        else {}
    )
    profiles = {
        p.user_id: p
        for p in await db.scalars(
            select(UserProfile).where(UserProfile.user_id.in_(ids))
        )
    }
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
