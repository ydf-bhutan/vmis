import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.permissions.services import require_permission
from app.modules.sdgs.schemas import (
    SDGCreate,
    SDGRead,
    SDGStatusUpdate,
    SDGUpdate,
)
from app.modules.sdgs.services import (
    create_sdg,
    delete_sdg,
    get_sdg,
    get_sdgs,
    set_sdg_status,
    update_sdg,
)
from app.modules.users.models import User
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    pagination_params,
)

router = APIRouter(prefix="/api/v1/sdgs", tags=["sdgs"])


@router.get("", response_model=PaginatedApiResponse[SDGRead])
async def list_sdg_records(
    _: User = Depends(require_permission("sdgs.read")),
    session: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
    search: str | None = Query(default=None, max_length=255),
    is_active: bool | None = None,
    sort_by: Literal["number", "name", "status", "created_at"] = "number",
    sort_order: Literal["asc", "desc"] = "asc",
) -> PaginatedApiResponse[SDGRead]:
    sdgs, meta = await get_sdgs(
        session, pagination, search, is_active, sort_by, sort_order
    )
    return PaginatedApiResponse[SDGRead](
        message="SDGs retrieved successfully",
        data=[SDGRead.model_validate(sdg) for sdg in sdgs],
        meta=meta,
    )


@router.get("/{sdg_id}", response_model=ApiResponse[SDGRead])
async def retrieve_sdg(
    sdg_id: uuid.UUID,
    _: User = Depends(require_permission("sdgs.read")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[SDGRead]:
    sdg = await get_sdg(session, sdg_id)
    return ApiResponse[SDGRead](
        message="SDG retrieved successfully",
        data=SDGRead.model_validate(sdg),
    )


@router.post(
    "",
    response_model=ApiResponse[SDGRead],
    status_code=status.HTTP_201_CREATED,
)
async def post_sdg(
    data: SDGCreate,
    _: User = Depends(require_permission("sdgs.create")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[SDGRead]:
    sdg = await create_sdg(session, data)
    return ApiResponse[SDGRead](
        message="SDG created successfully",
        data=SDGRead.model_validate(sdg),
    )


@router.put("/{sdg_id}", response_model=ApiResponse[SDGRead])
async def put_sdg(
    sdg_id: uuid.UUID,
    data: SDGUpdate,
    _: User = Depends(require_permission("sdgs.update")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[SDGRead]:
    sdg = await update_sdg(session, sdg_id, data)
    return ApiResponse[SDGRead](
        message="SDG updated successfully",
        data=SDGRead.model_validate(sdg),
    )


@router.patch("/{sdg_id}/status", response_model=ApiResponse[SDGRead])
async def patch_sdg_status(
    sdg_id: uuid.UUID,
    data: SDGStatusUpdate,
    _: User = Depends(require_permission("sdgs.deactivate")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[SDGRead]:
    sdg = await set_sdg_status(session, sdg_id, data.is_active)
    return ApiResponse[SDGRead](
        message="SDG status updated successfully",
        data=SDGRead.model_validate(sdg),
    )


@router.delete("/{sdg_id}", response_model=ApiResponse[None])
async def remove_sdg(
    sdg_id: uuid.UUID,
    _: User = Depends(require_permission("sdgs.delete")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[None]:
    await delete_sdg(session, sdg_id)
    return ApiResponse[None](message="SDG deleted successfully", data=None)
