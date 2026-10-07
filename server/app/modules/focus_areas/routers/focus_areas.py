import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.focus_areas.schemas import (
    FocusAreaCreate,
    FocusAreaRead,
    FocusAreaUpdate,
)
from app.modules.focus_areas.services import (
    create_focus_area,
    delete_focus_area,
    get_focus_area,
    get_focus_areas,
    update_focus_area,
)
from app.modules.permissions.services.authorization import require_permission
from app.modules.users.models import User
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    pagination_params,
)

router = APIRouter(
    prefix="/api/v1/focus-areas",
    tags=["focus-areas"],
)


@router.get(
    "",
    response_model=PaginatedApiResponse[FocusAreaRead],
)
async def list_focus_areas(
    search: str | None = Query(default=None),
    _: User = Depends(require_permission("focus_areas.read")),
    session: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
) -> PaginatedApiResponse[FocusAreaRead]:

    focus_areas, meta = await get_focus_areas(
        session,
        pagination,
        search=search,
    )

    return PaginatedApiResponse[FocusAreaRead](
        message="Focus areas retrieved successfully",
        data=[
            FocusAreaRead.model_validate(item)
            for item in focus_areas
        ],
        meta=meta,
    )


@router.get(
    "/{focus_area_id}",
    response_model=ApiResponse[FocusAreaRead],
)
async def retrieve_focus_area(
    focus_area_id: uuid.UUID,
    _: User = Depends(require_permission("focus_areas.read")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[FocusAreaRead]:

    focus_area = await get_focus_area(
        session,
        focus_area_id,
    )

    return ApiResponse[FocusAreaRead](
        message="Focus area retrieved successfully",
        data=FocusAreaRead.model_validate(focus_area),
    )


@router.post(
    "",
    response_model=ApiResponse[FocusAreaRead],
    status_code=201,
)
async def add_focus_area(
    payload: FocusAreaCreate,
    current_user: User = Depends(
        require_permission("focus_areas.create")
    ),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[FocusAreaRead]:

    focus_area = await create_focus_area(
        session,
        payload,
        current_user.id,
    )

    return ApiResponse[FocusAreaRead](
        message="Focus area created successfully",
        data=FocusAreaRead.model_validate(focus_area),
    )


@router.patch(
    "/{focus_area_id}",
    response_model=ApiResponse[FocusAreaRead],
)
async def edit_focus_area(
    focus_area_id: uuid.UUID,
    payload: FocusAreaUpdate,
    current_user: User = Depends(
        require_permission("focus_areas.update")
    ),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[FocusAreaRead]:

    focus_area = await update_focus_area(
        session,
        focus_area_id,
        payload,
        current_user.id,
    )

    return ApiResponse[FocusAreaRead](
        message="Focus area updated successfully",
        data=FocusAreaRead.model_validate(focus_area),
    )


@router.delete(
    "/{focus_area_id}",
    response_model=ApiResponse[None],
)
async def remove_focus_area(
    focus_area_id: uuid.UUID,
    current_user: User = Depends(
        require_permission("focus_areas.delete")
    ),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[None]:

    await delete_focus_area(
        session,
        focus_area_id,
        current_user.id,
    )

    return ApiResponse[None](
        message="Focus area deleted successfully",
        data=None,
    )
