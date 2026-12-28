import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.permissions.services import require_permission
from app.modules.resource_categories.schemas.resource_category import (
    ResourceCategoryCreate,
    ResourceCategoryRead,
    ResourceCategoryUpdate,
)
from app.modules.resource_categories.services.resource_categories import (
    create_resource_category,
    delete_resource_category,
    get_resource_categories,
    get_resource_category,
    set_resource_category_status,
    update_resource_category,
)
from app.modules.users.models import User
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    pagination_params,
)
from app.shared.catalog_schemas import ResourceStatusUpdate

router = APIRouter(prefix="/api/v1/resource-categories", tags=["resource categories"])


@router.get("", response_model=PaginatedApiResponse[ResourceCategoryRead])
async def list_categories(
    _: User = Depends(require_permission("resource_categories.read")),
    session: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
    search: str | None = Query(default=None, max_length=255),
    is_active: bool | None = None,
    sort_by: Literal["name", "status", "created_at"] = "name",
    sort_order: Literal["asc", "desc"] = "asc",
) -> PaginatedApiResponse[ResourceCategoryRead]:
    categories, meta = await get_resource_categories(
        session, pagination, search, is_active, sort_by, sort_order
    )
    return PaginatedApiResponse[ResourceCategoryRead](
        message="Resource categories retrieved successfully",
        data=[ResourceCategoryRead.model_validate(category) for category in categories],
        meta=meta,
    )


@router.get("/{category_id}", response_model=ApiResponse[ResourceCategoryRead])
async def retrieve_category(
    category_id: uuid.UUID,
    _: User = Depends(require_permission("resource_categories.read")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[ResourceCategoryRead]:
    category = await get_resource_category(session, category_id)
    return ApiResponse[ResourceCategoryRead](
        message="Resource category retrieved successfully",
        data=ResourceCategoryRead.model_validate(category),
    )


@router.post(
    "",
    response_model=ApiResponse[ResourceCategoryRead],
    status_code=status.HTTP_201_CREATED,
)
async def post_category(
    data: ResourceCategoryCreate,
    actor: User = Depends(require_permission("resource_categories.create")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[ResourceCategoryRead]:
    category = await create_resource_category(session, data, actor=actor)
    return ApiResponse[ResourceCategoryRead](
        message="Resource category created successfully",
        data=ResourceCategoryRead.model_validate(category),
    )


@router.put("/{category_id}", response_model=ApiResponse[ResourceCategoryRead])
async def put_category(
    category_id: uuid.UUID,
    data: ResourceCategoryUpdate,
    actor: User = Depends(require_permission("resource_categories.update")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[ResourceCategoryRead]:
    category = await update_resource_category(session, category_id, data, actor=actor)
    return ApiResponse[ResourceCategoryRead](
        message="Resource category updated successfully",
        data=ResourceCategoryRead.model_validate(category),
    )


@router.patch("/{category_id}/status", response_model=ApiResponse[ResourceCategoryRead])
async def patch_category_status(
    category_id: uuid.UUID,
    data: ResourceStatusUpdate,
    actor: User = Depends(require_permission("resource_categories.deactivate")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[ResourceCategoryRead]:
    category = await set_resource_category_status(
        session, category_id, data.is_active, actor=actor
    )
    return ApiResponse[ResourceCategoryRead](
        message="Resource category status updated successfully",
        data=ResourceCategoryRead.model_validate(category),
    )


@router.delete("/{category_id}", response_model=ApiResponse[None])
async def remove_category(
    category_id: uuid.UUID,
    actor: User = Depends(require_permission("resource_categories.delete")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[None]:
    await delete_resource_category(session, category_id, actor=actor)
    return ApiResponse[None](
        message="Resource category deleted successfully", data=None
    )
