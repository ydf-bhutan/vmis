import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.db.session import get_db
from app.modules.files.routers.dependencies import get_file_service
from app.modules.files.schemas.file import DownloadResponse
from app.modules.files.services.files import FileService
from app.modules.onboarding.services.common import (
    WorkflowActor,
    get_actor,
    require_actor_permission,
)
from app.modules.onboarding.services.review_policy import (
    get_programme_settings as get_settings,
)
from app.modules.permissions.services import require_permission
from app.modules.portfolios.services.access import (
    can_manage_profile,
    can_view_coordinator_profile,
    can_view_volunteer_profile,
)
from app.modules.users.models import User, UserStatus
from app.modules.users.schemas import (
    AccessLinkRead,
    ManagedUserCreate,
    ManagedUserDetailRead,
    ManagedUserRead,
    ManagedUserUpdate,
    UserStatusUpdate,
)
from app.modules.users.schemas.deletion import UserDelete
from app.modules.users.services.avatars import avatar_download
from app.modules.users.services.deletion import delete_user
from app.modules.users.services.management import (
    create_user,
    get_user,
    get_users,
    send_account_link,
    set_user_status,
    update_user,
)
from app.modules.users.services.management_scope import allowed_user_ids, require_target
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    pagination_params,
)

router = APIRouter(prefix="/api/v1/users", tags=["user management"])


@router.delete(
    "/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Delete a user account while retaining historical records",
)
async def remove_user(
    user_id: uuid.UUID,
    data: UserDelete,
    actor: WorkflowActor = Depends(require_actor_permission("users.delete")),
    session: AsyncSession = Depends(get_db),
) -> Response:
    await delete_user(session, actor, user_id, data)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("", response_model=PaginatedApiResponse[ManagedUserRead])
async def list_users(
    current_user: User = Depends(require_permission("users.read")),
    session: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
    search: str | None = Query(default=None, max_length=255),
    account_status: UserStatus | None = Query(default=None, alias="status"),
    role_id: uuid.UUID | None = None,
    dzongkhag: str | None = Query(default=None, max_length=200),
    organization: str | None = Query(default=None, max_length=255),
    sort_by: Literal["created_at", "email", "status"] = "created_at",
    sort_order: Literal["asc", "desc"] = "desc",
) -> PaginatedApiResponse[ManagedUserRead]:
    scoped_ids = await allowed_user_ids(session, current_user)
    users, meta = await get_users(
        session,
        pagination,
        search,
        account_status,
        role_id,
        dzongkhag,
        organization,
        sort_by,
        sort_order,
        scoped_ids=scoped_ids,
    )
    return PaginatedApiResponse[ManagedUserRead](
        message="Users retrieved successfully", data=users, meta=meta
    )


@router.get("/{user_id}", response_model=ApiResponse[ManagedUserDetailRead])
async def retrieve_user(
    user_id: uuid.UUID,
    current_user: User = Depends(require_permission("users.read")),
    actor: WorkflowActor = Depends(get_actor),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[ManagedUserDetailRead]:
    await require_target(session, current_user, user_id)
    user = await get_user(session, user_id)
    user.can_view_volunteer_profile = await can_view_volunteer_profile(
        session, actor, user_id
    )
    user.can_view_coordinator_profile = await can_view_coordinator_profile(
        session, actor, user_id
    )
    user.can_manage_profile = can_manage_profile(actor)
    return ApiResponse[ManagedUserDetailRead](
        message="User retrieved successfully", data=user
    )


@router.post(
    "",
    response_model=ApiResponse[ManagedUserRead],
    status_code=status.HTTP_201_CREATED,
)
async def post_user(
    data: ManagedUserCreate,
    current_user: User = Depends(require_permission("users.create")),
    _: User = Depends(require_permission("roles.assign")),
    session: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[ManagedUserRead]:
    user = await create_user(session, data, current_user, settings)
    return ApiResponse[ManagedUserRead](
        message="User created and invitation queued successfully", data=user
    )


@router.put("/{user_id}", response_model=ApiResponse[ManagedUserRead])
async def put_user(
    user_id: uuid.UUID,
    data: ManagedUserUpdate,
    current_user: User = Depends(require_permission("users.update")),
    _: User = Depends(require_permission("roles.assign")),
    session: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[ManagedUserRead]:
    await require_target(session, current_user, user_id)
    user = await update_user(session, user_id, data, current_user, settings)
    return ApiResponse[ManagedUserRead](message="User updated successfully", data=user)


@router.patch("/{user_id}/status", response_model=ApiResponse[ManagedUserRead])
async def patch_user_status(
    user_id: uuid.UUID,
    data: UserStatusUpdate,
    current_user: User = Depends(require_permission("users.deactivate")),
    _: User = Depends(require_permission("users.activate")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[ManagedUserRead]:
    await require_target(session, current_user, user_id)
    user = await set_user_status(session, user_id, data.status, current_user)
    return ApiResponse[ManagedUserRead](
        message="User status updated successfully", data=user
    )


@router.post("/{user_id}/activate", response_model=ApiResponse[ManagedUserRead])
async def activate_user(
    user_id: uuid.UUID,
    current_user: User = Depends(require_permission("users.activate")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[ManagedUserRead]:
    await require_target(session, current_user, user_id)
    user = await set_user_status(session, user_id, UserStatus.ACTIVE, current_user)
    return ApiResponse[ManagedUserRead](
        message="User activated successfully", data=user
    )


@router.post("/{user_id}/deactivate", response_model=ApiResponse[ManagedUserRead])
async def deactivate_user(
    user_id: uuid.UUID,
    current_user: User = Depends(require_permission("users.deactivate")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[ManagedUserRead]:
    await require_target(session, current_user, user_id)
    user = await set_user_status(session, user_id, UserStatus.DEACTIVATED, current_user)
    return ApiResponse[ManagedUserRead](
        message="User deactivated successfully", data=user
    )


@router.post("/{user_id}/resend-invitation", response_model=ApiResponse[AccessLinkRead])
async def resend_invitation(
    user_id: uuid.UUID,
    request: Request,
    current_user: User = Depends(require_permission("users.resend_invitation")),
    session: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[AccessLinkRead]:
    await require_target(session, current_user, user_id)
    result = await send_account_link(
        session, user_id, "INVITATION", settings, request, actor_id=current_user.id
    )
    return ApiResponse[AccessLinkRead](
        message="Invitation queued successfully", data=result
    )


@router.post("/{user_id}/recovery-link", response_model=ApiResponse[AccessLinkRead])
async def send_recovery_link(
    user_id: uuid.UUID,
    request: Request,
    current_user: User = Depends(require_permission("users.send_recovery_link")),
    session: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[AccessLinkRead]:
    await require_target(session, current_user, user_id)
    result = await send_account_link(
        session, user_id, "RECOVERY", settings, request, actor_id=current_user.id
    )
    return ApiResponse[AccessLinkRead](
        message="Password recovery link queued successfully", data=result
    )


@router.get(
    "/{user_id}/avatar-url", response_model=ApiResponse[DownloadResponse | None]
)
async def managed_user_avatar(
    user_id: uuid.UUID,
    response: Response,
    current_user: User = Depends(require_permission("users.read")),
    actor: WorkflowActor = Depends(get_actor),
    session: AsyncSession = Depends(get_db),
    files: FileService = Depends(get_file_service),
):
    await require_target(session, current_user, user_id)
    await get_user(session, user_id)
    response.headers["Cache-Control"] = "no-store"
    return {"data": await avatar_download(files, actor, user_id=user_id)}
