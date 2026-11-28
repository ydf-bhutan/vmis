import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.onboarding.services.common import (
    WorkflowActor,
    require_actor_permission,
)
from app.modules.qualifications.repositories.qualifications import list_qualifications
from app.modules.qualifications.schemas.qualification import (
    QualificationCreate,
    QualificationRead,
    QualificationUpdate,
)
from app.modules.qualifications.services import qualifications as service
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    pagination_params,
)
from app.shared.catalog_schemas import ResourceStatusUpdate

router = APIRouter(
    prefix="/api/v1/admin/qualifications", tags=["qualification management"]
)


@router.get("", response_model=PaginatedApiResponse[QualificationRead])
async def listing(
    search: str | None = Query(None, max_length=255),
    is_active: bool | None = None,
    sort_order: Literal["asc", "desc"] = "asc",
    pagination: PaginationParams = Depends(pagination_params),
    actor: WorkflowActor = Depends(require_actor_permission("qualifications.read")),
    db: AsyncSession = Depends(get_db),
):
    actor.require("qualifications.read")
    rows, meta = await list_qualifications(
        db, pagination, search, is_active, sort_order
    )
    return {"data": rows, "meta": meta}


@router.post("", response_model=ApiResponse[QualificationRead], status_code=201)
async def create(
    data: QualificationCreate,
    actor: WorkflowActor = Depends(require_actor_permission("qualifications.create")),
    db: AsyncSession = Depends(get_db),
):
    return {"data": await service.save(db, actor, data)}


@router.get("/{identifier}", response_model=ApiResponse[QualificationRead])
async def get_one(
    identifier: uuid.UUID,
    actor: WorkflowActor = Depends(require_actor_permission("qualifications.read")),
    db: AsyncSession = Depends(get_db),
):
    actor.require("qualifications.read")
    return {"data": await service.get_one(db, identifier)}


@router.patch("/{identifier}", response_model=ApiResponse[QualificationRead])
async def update(
    identifier: uuid.UUID,
    data: QualificationUpdate,
    actor: WorkflowActor = Depends(require_actor_permission("qualifications.update")),
    db: AsyncSession = Depends(get_db),
):
    return {"data": await service.save(db, actor, data, identifier)}


@router.patch("/{identifier}/status", response_model=ApiResponse[QualificationRead])
async def status(
    identifier: uuid.UUID,
    data: ResourceStatusUpdate,
    actor: WorkflowActor = Depends(
        require_actor_permission("qualifications.deactivate")
    ),
    db: AsyncSession = Depends(get_db),
):
    return {"data": await service.set_active(db, actor, identifier, data.is_active)}


@router.delete("/{identifier}", response_model=ApiResponse[None])
async def delete(
    identifier: uuid.UUID,
    actor: WorkflowActor = Depends(require_actor_permission("qualifications.delete")),
    db: AsyncSession = Depends(get_db),
):
    await service.delete(db, actor, identifier)
    return {"data": None, "message": "Qualification deleted successfully"}
