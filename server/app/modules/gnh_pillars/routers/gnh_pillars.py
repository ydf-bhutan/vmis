import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.gnh_pillars.schemas import (
    GNHPillarCreate,
    GNHPillarRead,
    GNHPillarUpdate,
)
from app.modules.gnh_pillars.services import (
    create_gnh_pillar,
    delete_gnh_pillar,
    get_gnh_pillar,
    get_gnh_pillars,
    update_gnh_pillar,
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
    prefix="/api/v1/gnh-pillars",
    tags=["gnh-pillars"],
)


@router.get(
    "",
    response_model=PaginatedApiResponse[GNHPillarRead],
)
async def list_pillars(
    search: str | None = Query(default=None),
    _: User = Depends(require_permission("gnh_pillars.read")),
    session: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
) -> PaginatedApiResponse[GNHPillarRead]:

    pillars, meta = await get_gnh_pillars(
        session,
        pagination,
        search=search,
    )

    return PaginatedApiResponse[GNHPillarRead](
        message="GNH pillars retrieved successfully",
        data=[
            GNHPillarRead.model_validate(item)
            for item in pillars
        ],
        meta=meta,
    )


@router.get(
    "/{gnh_pillar_id}",
    response_model=ApiResponse[GNHPillarRead],
)
async def retrieve_pillar(
    gnh_pillar_id: uuid.UUID,
    _: User = Depends(require_permission("gnh_pillars.read")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[GNHPillarRead]:

    pillar = await get_gnh_pillar(
        session,
        gnh_pillar_id,
    )

    return ApiResponse[GNHPillarRead](
        message="GNH pillar retrieved successfully",
        data=GNHPillarRead.model_validate(pillar),
    )


@router.post(
    "",
    response_model=ApiResponse[GNHPillarRead],
    status_code=201,
)
async def add_pillar(
    payload: GNHPillarCreate,
    current_user: User = Depends(
        require_permission("gnh_pillars.create")
    ),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[GNHPillarRead]:

    pillar = await create_gnh_pillar(
        session,
        payload,
        current_user.id,
    )

    return ApiResponse[GNHPillarRead](
        message="GNH pillar created successfully",
        data=GNHPillarRead.model_validate(pillar),
    )


@router.patch(
    "/{gnh_pillar_id}",
    response_model=ApiResponse[GNHPillarRead],
)
async def edit_pillar(
    gnh_pillar_id: uuid.UUID,
    payload: GNHPillarUpdate,
    current_user: User = Depends(
        require_permission("gnh_pillars.update")
    ),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[GNHPillarRead]:

    pillar = await update_gnh_pillar(
        session,
        gnh_pillar_id,
        payload,
        current_user.id,
    )

    return ApiResponse[GNHPillarRead](
        message="GNH pillar updated successfully",
        data=GNHPillarRead.model_validate(pillar),
    )

@router.delete(
    "/{gnh_pillar_id}",
    response_model=ApiResponse[None],
)
async def remove_pillar(
    gnh_pillar_id: uuid.UUID,
    current_user: User = Depends(
        require_permission("gnh_pillars.delete")
    ),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[None]:

    await delete_gnh_pillar(
        session,
        gnh_pillar_id,
        current_user.id,
    )

    return ApiResponse[None](
        message="GNH pillar deleted successfully",
        data=None,
    )
