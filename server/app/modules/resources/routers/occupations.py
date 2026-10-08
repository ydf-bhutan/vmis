import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.permissions.services import require_permission
from app.modules.resources.models.occupation import Occupation
from app.modules.resources.repositories.named_catalogs import list_records
from app.modules.resources.schemas.named_catalog import (
    CatalogStatusUpdate,
    OccupationCreate,
    OccupationRead,
)
from app.modules.resources.services import named_catalogs as service
from app.modules.users.models import User
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    pagination_params,
)

router = APIRouter(prefix="/api/v1/occupations", tags=["occupations"])


@router.get("", response_model=PaginatedApiResponse[OccupationRead])
async def list_catalog(
    _: User = Depends(require_permission("occupations.read")),
    session: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
    search: str | None = Query(default=None, max_length=255),
    is_active: bool | None = None,
    sort_by: Literal["name", "status", "created_at"] = "name",
    sort_order: Literal["asc", "desc"] = "asc",
) -> PaginatedApiResponse[OccupationRead]:
    rows, meta = await list_records(
        session, Occupation, pagination, search, is_active, sort_by, sort_order
    )
    return PaginatedApiResponse[OccupationRead](
        message="Occupations retrieved successfully",
        data=[OccupationRead.model_validate(row) for row in rows],
        meta=meta,
    )


@router.get("/{occupation_id}", response_model=ApiResponse[OccupationRead])
async def get_catalog_record(
    occupation_id: uuid.UUID,
    _: User = Depends(require_permission("occupations.read")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[OccupationRead]:
    row = await service.retrieve(session, Occupation, occupation_id, "Occupation")
    return ApiResponse[OccupationRead](
        message="Occupation retrieved successfully",
        data=OccupationRead.model_validate(row),
    )


@router.post(
    "", response_model=ApiResponse[OccupationRead], status_code=status.HTTP_201_CREATED
)
async def create_catalog_record(
    data: OccupationCreate,
    _: User = Depends(require_permission("occupations.create")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[OccupationRead]:
    row = await service.create(session, Occupation, data, "Occupation")
    return ApiResponse[OccupationRead](
        message="Occupation created successfully",
        data=OccupationRead.model_validate(row),
    )


@router.put("/{occupation_id}", response_model=ApiResponse[OccupationRead])
async def update_catalog_record(
    occupation_id: uuid.UUID,
    data: OccupationCreate,
    _: User = Depends(require_permission("occupations.update")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[OccupationRead]:
    row = await service.update(session, Occupation, occupation_id, data, "Occupation")
    return ApiResponse[OccupationRead](
        message="Occupation updated successfully",
        data=OccupationRead.model_validate(row),
    )


@router.patch("/{occupation_id}/status", response_model=ApiResponse[OccupationRead])
async def update_catalog_status(
    occupation_id: uuid.UUID,
    data: CatalogStatusUpdate,
    _: User = Depends(require_permission("occupations.deactivate")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[OccupationRead]:
    row = await service.set_status(
        session, Occupation, occupation_id, data.is_active, "Occupation"
    )
    return ApiResponse[OccupationRead](
        message="Occupation status updated successfully",
        data=OccupationRead.model_validate(row),
    )


@router.delete("/{occupation_id}", response_model=ApiResponse[None])
async def delete_catalog_record(
    occupation_id: uuid.UUID,
    _: User = Depends(require_permission("occupations.delete")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[None]:
    await service.delete(session, Occupation, occupation_id, "Occupation")
    return ApiResponse[None](message="Occupation deleted successfully", data=None)
