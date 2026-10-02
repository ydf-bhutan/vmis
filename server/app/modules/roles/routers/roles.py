import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.permissions.services.authorization import require_permission
from app.modules.roles.schemas import RoleCreate, RoleRead, RoleStatusUpdate, RoleUpdate
from app.modules.roles.services import (
    create_role,
    get_role,
    set_role_status,
    update_role,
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
    roles, meta = await fetch_roles(session, pagination)
    data = [
        RoleRead(
            id=role.id,
            code=role.code,
            name=role.name,
            description=role.description,
            is_system_role=role.is_system_role,
            is_active=role.is_active,
            permission_ids=sorted(
                (association.permission_id for association in role.permissions), key=str
            ),
            permissions=[
                association.permission.code for association in role.permissions
            ],
        )
        for role in roles
    ]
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
    _: User = Depends(require_permission("roles.create")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[RoleRead]:
    role = await create_role(session, data)
    return ApiResponse[RoleRead](message="Role created successfully", data=role)


@router.put("/{role_id}", response_model=ApiResponse[RoleRead])
async def put_role(
    role_id: uuid.UUID,
    data: RoleUpdate,
    _: User = Depends(require_permission("roles.update")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[RoleRead]:
    role = await update_role(session, role_id, data)
    return ApiResponse[RoleRead](message="Role updated successfully", data=role)


@router.patch("/{role_id}/status", response_model=ApiResponse[RoleRead])
async def patch_role_status(
    role_id: uuid.UUID,
    data: RoleStatusUpdate,
    _: User = Depends(require_permission("roles.update")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[RoleRead]:
    role = await set_role_status(session, role_id, data.is_active)
    return ApiResponse[RoleRead](message="Role status updated successfully", data=role)
