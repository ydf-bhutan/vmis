from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.db.session import get_db
from app.modules.files.routers.dependencies import get_file_service
from app.modules.files.schemas.file import DownloadResponse
from app.modules.files.services import FileService
from app.modules.onboarding.services.common import (
    WorkflowActor,
    found,
    get_actor,
    require_actor_permission,
)
from app.modules.onboarding.services.review_policy import (
    get_programme_settings as get_settings,
)
from app.modules.users.models import UserProfile
from app.modules.volunteers.repositories.profiles import profile_with_programme
from app.modules.volunteers.schemas.consent import (
    ConsentCreate,
    ConsentResponse,
    ConsentUpdate,
)
from app.modules.volunteers.schemas.directory import VolunteerEligibility
from app.modules.volunteers.schemas.profile import (
    OwnPersonalProfileResponse,
    PersonalProfileUpdate,
    VolunteerProfileResponse,
    VolunteerProfileUpdate,
)
from app.modules.volunteers.services import consents, eligibility, profiles
from app.modules.volunteers.services.registration import register_existing_account
from app.shared import ApiResponse
from app.shared.api_documentation import operation_description

router = APIRouter(prefix="/api/v1/me", tags=["Volunteer onboarding (own)"])


@router.post(
    "/volunteer-registration",
    response_model=ApiResponse[VolunteerEligibility],
    summary="Submit a volunteer application",
    description="Submit the current verified account for volunteer review. Approval is required to grant the Volunteer role.",
)
async def register_volunteer_account(
    actor: WorkflowActor = Depends(require_actor_permission("profile.update")),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    await register_existing_account(db, actor, settings)
    return {
        "data": await eligibility.calculate(
            db, settings, actor.user_id, include_application=True
        )
    }


@router.get(
    "/profile",
    response_model=ApiResponse[OwnPersonalProfileResponse],
    summary="GET me/profile",
    description=operation_description("/api/v1/me/profile", "GET"),
)
async def personal(
    actor: WorkflowActor = Depends(require_actor_permission("profile.read")),
    db: AsyncSession = Depends(get_db),
):
    actor.require("profile.read")
    return {"data": found(await db.get(UserProfile, actor.user_id), "Profile")}


@router.patch(
    "/profile",
    response_model=ApiResponse[OwnPersonalProfileResponse],
    summary="PATCH me/profile",
    description=operation_description("/api/v1/me/profile", "PATCH"),
)
async def update_personal(
    data: PersonalProfileUpdate,
    actor: WorkflowActor = Depends(require_actor_permission("profile.update")),
    db: AsyncSession = Depends(get_db),
):
    return {"data": await profiles.update_personal(db, actor, data)}


@router.get(
    "/volunteer-profile",
    response_model=ApiResponse[VolunteerProfileResponse],
    summary="GET me/volunteer-profile",
    description=operation_description("/api/v1/me/volunteer-profile", "GET"),
)
async def volunteer(
    actor: WorkflowActor = Depends(get_actor), db: AsyncSession = Depends(get_db)
):
    actor.require_volunteer_enrollment()
    profile = await profile_with_programme(db, actor.user_id)
    return {
        "data": found(
            profile if profile and profile.programme_id is not None else None,
            "Volunteer profile",
        )
    }


@router.patch(
    "/volunteer-profile",
    response_model=ApiResponse[VolunteerProfileResponse],
    summary="PATCH me/volunteer-profile",
    description=operation_description("/api/v1/me/volunteer-profile", "PATCH"),
)
async def update_volunteer(
    data: VolunteerProfileUpdate,
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
):
    actor.require_volunteer_enrollment()
    return {"data": await profiles.update_volunteer(db, actor, data)}


@router.get(
    "/volunteer-consent",
    response_model=ApiResponse[ConsentResponse],
    summary="GET me/volunteer-consent",
    description=operation_description("/api/v1/me/volunteer-consent", "GET"),
)
async def consent(
    actor: WorkflowActor = Depends(get_actor), db: AsyncSession = Depends(get_db)
):
    return {"data": await consents.detail(db, await consents.owned_current(db, actor))}


@router.post(
    "/volunteer-consent",
    status_code=201,
    response_model=ApiResponse[ConsentResponse],
    summary="POST me/volunteer-consent",
    description=operation_description("/api/v1/me/volunteer-consent", "POST"),
)
async def submit(
    data: ConsentCreate,
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
    files: FileService = Depends(get_file_service),
):
    return {
        "data": await consents.detail(db, await consents.submit(db, actor, data, files))
    }


@router.patch(
    "/volunteer-consent",
    response_model=ApiResponse[ConsentResponse],
    summary="PATCH me/volunteer-consent",
    description=operation_description("/api/v1/me/volunteer-consent", "PATCH"),
)
async def edit(
    data: ConsentUpdate,
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
    files: FileService = Depends(get_file_service),
):
    return {
        "data": await consents.detail(db, await consents.edit(db, actor, data, files))
    }


@router.post(
    "/volunteer-consent/resubmit",
    response_model=ApiResponse[ConsentResponse],
    summary="POST me/volunteer-consent/resubmit",
    description=operation_description("/api/v1/me/volunteer-consent/resubmit", "POST"),
)
async def resubmit(
    actor: WorkflowActor = Depends(get_actor), db: AsyncSession = Depends(get_db)
):
    return {"data": await consents.detail(db, await consents.resubmit(db, actor))}


@router.get(
    "/volunteer-consent/document-url",
    response_model=ApiResponse[DownloadResponse],
    summary="GET me/volunteer-consent/document-url",
    description=operation_description(
        "/api/v1/me/volunteer-consent/document-url", "GET"
    ),
)
async def document(
    preview: bool = Query(False),
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
    files: FileService = Depends(get_file_service),
):
    row = await consents.owned_current(db, actor)

    async def allowed(file):
        return file.id == row.document_file_id

    return {
        "data": await files.create_domain_download_url(
            row.document_file_id, actor=actor, authorize=allowed, preview=preview
        )
    }


@router.get(
    "/volunteer-eligibility",
    response_model=ApiResponse[VolunteerEligibility],
    description=operation_description("/api/v1/me/volunteer-eligibility", "GET"),
)
async def eligible(
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    return {
        "data": await eligibility.calculate(
            db, settings, actor.user_id, include_application=True
        )
    }
