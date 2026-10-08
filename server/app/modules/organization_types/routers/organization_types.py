import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.organization_types.schemas import (
    OrganizationTypeCreate,
    OrganizationTypeRead,
    OrganizationTypeStatusUpdate,
    OrganizationTypeUpdate,
)
from app.modules.organization_types.services import (
    create_organization_type,
    delete_organization_type,
    get_organization_type,
    get_organization_types,
    set_organization_type_status,
    update_organization_type,
)
from app.modules.permissions.services import require_permission
from app.modules.users.models import User
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    pagination_params,
)

router = APIRouter(prefix="/api/v1/organization-types", tags=["organization types"])


@router.get("", response_model=PaginatedApiResponse[OrganizationTypeRead])
async def list_organization_type_records(
    _: User = Depends(require_permission("organization_types.read")),
    session: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
    search: str | None = Query(default=None, max_length=255),
    is_active: bool | None = None,
    sort_by: Literal["number", "name", "status", "created_at"] = "number",
    sort_order: Literal["asc", "desc"] = "asc",
) -> PaginatedApiResponse[OrganizationTypeRead]:
    records, meta = await get_organization_types(
        session, pagination, search, is_active, sort_by, sort_order
    )
    return PaginatedApiResponse[OrganizationTypeRead](
        message="Organization types retrieved successfully",
        data=[OrganizationTypeRead.model_validate(record) for record in records],
        meta=meta,
    )


@router.get("/{type_id}", response_model=ApiResponse[OrganizationTypeRead])
async def retrieve_organization_type(
    type_id: uuid.UUID,
    _: User = Depends(require_permission("organization_types.read")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[OrganizationTypeRead]:
    record = await get_organization_type(session, type_id)
    return ApiResponse[OrganizationTypeRead](
        message="Organization type retrieved successfully", data=record
    )


@router.post(
    "",
    response_model=ApiResponse[OrganizationTypeRead],
    status_code=status.HTTP_201_CREATED,
)
async def post_organization_type(
    data: OrganizationTypeCreate,
    _: User = Depends(require_permission("organization_types.create")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[OrganizationTypeRead]:
    record = await create_organization_type(session, data)
    return ApiResponse[OrganizationTypeRead](
        message="Organization type created successfully", data=record
    )


@router.put("/{type_id}", response_model=ApiResponse[OrganizationTypeRead])
async def put_organization_type(
    type_id: uuid.UUID,
    data: OrganizationTypeUpdate,
    _: User = Depends(require_permission("organization_types.update")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[OrganizationTypeRead]:
    record = await update_organization_type(session, type_id, data)
    return ApiResponse[OrganizationTypeRead](
        message="Organization type updated successfully", data=record
    )


@router.patch("/{type_id}/status", response_model=ApiResponse[OrganizationTypeRead])
async def patch_organization_type_status(
    type_id: uuid.UUID,
    data: OrganizationTypeStatusUpdate,
    _: User = Depends(require_permission("organization_types.deactivate")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[OrganizationTypeRead]:
    record = await set_organization_type_status(session, type_id, data.is_active)
    return ApiResponse[OrganizationTypeRead](
        message="Organization type status updated successfully", data=record
    )


@router.delete("/{type_id}", response_model=ApiResponse[None])
async def remove_organization_type(
    type_id: uuid.UUID,
    _: User = Depends(require_permission("organization_types.delete")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[None]:
    await delete_organization_type(session, type_id)
    return ApiResponse[None](
        message="Organization type deleted successfully", data=None
    )
