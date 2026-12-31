from fastapi import APIRouter, Depends, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.modules.auth.services.security import REFRESH_COOKIE_NAME
from app.modules.files.routers.dependencies import get_file_service
from app.modules.files.schemas.file import DownloadResponse
from app.modules.files.services.files import FileService
from app.modules.onboarding.services.common import WorkflowActor, get_actor
from app.modules.permissions.services.authorization import (
    get_current_user,
    require_permission,
)
from app.modules.users.models import User
from app.modules.users.schemas.account import AccountSettingsRead
from app.modules.users.schemas.appearance import Appearance
from app.modules.users.schemas.avatar import AvatarRead, AvatarUpdate
from app.modules.users.schemas.deletion import SelfDelete
from app.modules.users.schemas.identity import (
    AccountIdentityUpdate,
    UsernameAvailabilityInput,
    UsernameAvailabilityRead,
)
from app.modules.users.services.account import save_appearance, settings_view
from app.modules.users.services.avatars import avatar_download, update_avatar
from app.modules.users.services.deletion import delete_own_account
from app.modules.users.services.usernames import availability
from app.modules.volunteers.schemas.profile import PersonalProfileUpdate
from app.modules.volunteers.services.profiles import update_personal
from app.shared import ApiResponse

router = APIRouter(prefix="/api/v1/me", tags=["Account settings"])


@router.post(
    "/account/username-availability",
    response_model=ApiResponse[UsernameAvailabilityRead],
)
async def username_availability(
    data: UsernameAvailabilityInput,
    response: Response,
    user: User = Depends(require_permission("profile.update")),
    db: AsyncSession = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    return {
        "data": UsernameAvailabilityRead(
            username=data.username,
            available=await availability(db, user.id, data.username),
        )
    }


@router.patch("/account", response_model=ApiResponse[AccountSettingsRead])
async def edit_account(
    data: AccountIdentityUpdate,
    user: User = Depends(get_current_user),
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
):
    await update_personal(
        db, actor, PersonalProfileUpdate(**data.model_dump(exclude_unset=True))
    )
    return {"data": await settings_view(db, user, actor)}


@router.get(
    "/account",
    response_model=ApiResponse[AccountSettingsRead],
    summary="Get my account settings",
    description="Authenticated own-account identity, active unexpired roles and security timestamps. Programme details are returned only by the private portfolio API. Never returns password hashes or accepts a target user ID. Responses are not cached.",
)
async def account_settings(
    user: User = Depends(get_current_user),
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
):
    return ApiResponse[AccountSettingsRead](data=await settings_view(db, user, actor))


@router.put(
    "/appearance",
    response_model=ApiResponse[Appearance],
    summary="Save my appearance",
    description="Authenticated own account only. Replaces this account's theme, text size and motion preference. GET /api/v1/auth/me returns the saved value, or null while the account uses the defaults.",
)
async def set_appearance(
    data: Appearance,
    response: Response,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await save_appearance(db, user.id, data)
    response.headers["Cache-Control"] = "no-store"
    return {"data": data}


@router.get(
    "/avatar",
    response_model=ApiResponse[DownloadResponse | None],
    summary="Get my avatar display URL",
    description="Active bearer identity only. Returns a short-lived private inline image URL for this account's current avatar, or null. Accepts no user/file ID; never grants access to another account's private files. Cache-Control: no-store.",
)
async def get_avatar(
    actor: WorkflowActor = Depends(get_actor),
    service: FileService = Depends(get_file_service),
):
    return {"data": await avatar_download(service, actor)}


@router.patch(
    "/avatar",
    response_model=ApiResponse[AvatarRead],
    summary="Set my avatar",
    description="Requires profile.update and own-file access. Attach an owned READY USER_AVATAR upload verified as a static JPEG/PNG, up to 5 MiB and 4096 pixels per dimension. Atomically promotes the file, replaces the profile reference, audits the change and schedules old avatar cleanup. Extra fields and foreign/pending/expired/wrong-purpose uploads are rejected. Responses are not cached.",
)
async def set_avatar(
    data: AvatarUpdate,
    actor: WorkflowActor = Depends(get_actor),
    service: FileService = Depends(get_file_service),
):
    return {"data": await update_avatar(service, actor, data)}


@router.delete(
    "/avatar",
    response_model=ApiResponse[AvatarRead],
    summary="Remove my avatar",
    description="Requires profile.update. Idempotently clears only the authenticated account's avatar, records an audit event and schedules retired-image cleanup. No storage URL or arbitrary file ID is accepted.",
)
async def remove_avatar(
    actor: WorkflowActor = Depends(get_actor),
    service: FileService = Depends(get_file_service),
):
    return {"data": await update_avatar(service, actor, None)}


@router.post(
    "/account/delete", response_model=ApiResponse[None], summary="Delete my account"
)
async def delete_account(
    data: SelfDelete,
    response: Response,
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    await delete_own_account(db, actor, data.current_password)
    response.delete_cookie(
        REFRESH_COOKIE_NAME,
        path="/api/v1/auth",
        secure=settings.refresh_cookie_secure,
        httponly=True,
        samesite="lax",
    )
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse[None](message="Account deleted", data=None)
