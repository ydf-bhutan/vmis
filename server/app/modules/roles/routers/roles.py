import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.permissions.services.authorization import require_permission
from app.modules.roles.schemas import (
    RoleCreate,
    RolePermissionsUpdate,
    RoleRead,
    RoleStatusUpdate,
    RoleUpdate,
)
from app.modules.roles.services import (
    create_role,
    delete_role,
    get_role,
    set_role_status,
    update_role,
    update_role_permissions,
)
from app.modules.roles.services import get_roles as fetch_roles
from app.modules.users.models import User
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    pagination_params,
)

router = APIRouter(prefix="/api/v1/roles", tags=["roles"])


@router.get("", response_model=PaginatedApiResponse[RoleRead])
async def get_roles(
    _: User = Depends(require_permission("roles.read")),
    session: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
) -> PaginatedApiResponse[RoleRead]:
    data, meta = await fetch_roles(session, pagination)
    return PaginatedApiResponse[RoleRead](
        message="Roles retrieved successfully", data=data, meta=meta
    )


@router.get("/{role_id}", response_model=ApiResponse[RoleRead])
async def retrieve_role(
    role_id: uuid.UUID,
    _: User = Depends(require_permission("roles.read")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[RoleRead]:
    role = await get_role(session, role_id)
    return ApiResponse[RoleRead](message="Role retrieved successfully", data=role)


@router.post(
    "", response_model=ApiResponse[RoleRead], status_code=status.HTTP_201_CREATED
)
async def post_role(
    data: RoleCreate,
    actor: User = Depends(require_permission("roles.create")),
    __: User = Depends(require_permission("permissions.update")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[RoleRead]:
    role = await create_role(session, data, actor=actor)
    return ApiResponse[RoleRead](message="Role created successfully", data=role)


@router.put("/{role_id}", response_model=ApiResponse[RoleRead])
async def put_role(
    role_id: uuid.UUID,
    data: RoleUpdate,
    actor: User = Depends(require_permission("roles.update")),
    __: User = Depends(require_permission("permissions.update")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[RoleRead]:
    role = await update_role(session, role_id, data, actor=actor)
    return ApiResponse[RoleRead](message="Role updated successfully", data=role)


@router.patch("/{role_id}/status", response_model=ApiResponse[RoleRead])
async def patch_role_status(
    role_id: uuid.UUID,
    data: RoleStatusUpdate,
    actor: User = Depends(require_permission("roles.update")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[RoleRead]:
    role = await set_role_status(session, role_id, data.is_active, actor=actor)
    return ApiResponse[RoleRead](message="Role status updated successfully", data=role)


@router.put("/{role_id}/permissions", response_model=ApiResponse[RoleRead])
async def put_role_permissions(
    role_id: uuid.UUID,
    data: RolePermissionsUpdate,
    actor: User = Depends(require_permission("permissions.update")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[RoleRead]:
    role = await update_role_permissions(session, role_id, data, actor=actor)
    return ApiResponse[RoleRead](
        message="Role permissions updated successfully", data=role
    )


@router.delete("/{role_id}", response_model=ApiResponse[None])
async def remove_role(
    role_id: uuid.UUID,
    actor: User = Depends(require_permission("roles.delete")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[None]:
    await delete_role(session, role_id, actor=actor)
    return ApiResponse[None](message="Role deleted successfully", data=None)
