import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.permissions.services import require_permission
from app.modules.skills.models.skill import Skill
from app.modules.skills.schemas.named_catalog import (
    CatalogStatusUpdate,
    SkillCreate,
    SkillRead,
)
from app.modules.users.models import User
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    pagination_params,
)
from app.shared import named_catalog_service as service
from app.shared.named_catalogs import list_records

router = APIRouter(prefix="/api/v1/skills", tags=["skills"])


@router.get("", response_model=PaginatedApiResponse[SkillRead])
async def list_catalog(
    _: User = Depends(require_permission("skills.read")),
    session: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
    search: str | None = Query(default=None, max_length=255),
    is_active: bool | None = None,
    sort_by: Literal["name", "status", "created_at"] = "name",
    sort_order: Literal["asc", "desc"] = "asc",
) -> PaginatedApiResponse[SkillRead]:
    rows, meta = await list_records(
        session, Skill, pagination, search, is_active, sort_by, sort_order
    )
    return PaginatedApiResponse[SkillRead](
        message="Skills retrieved successfully",
        data=[SkillRead.model_validate(row) for row in rows],
        meta=meta,
    )


@router.get("/{skill_id}", response_model=ApiResponse[SkillRead])
async def get_catalog_record(
    skill_id: uuid.UUID,
    _: User = Depends(require_permission("skills.read")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[SkillRead]:
    row = await service.retrieve(session, Skill, skill_id, "Skill")
    return ApiResponse[SkillRead](
        message="Skill retrieved successfully", data=SkillRead.model_validate(row)
    )


@router.post(
    "", response_model=ApiResponse[SkillRead], status_code=status.HTTP_201_CREATED
)
async def create_catalog_record(
    data: SkillCreate,
    actor: User = Depends(require_permission("skills.create")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[SkillRead]:
    row = await service.create(session, Skill, data, "Skill", actor_id=actor.id)
    return ApiResponse[SkillRead](
        message="Skill created successfully", data=SkillRead.model_validate(row)
    )


@router.put("/{skill_id}", response_model=ApiResponse[SkillRead])
async def update_catalog_record(
    skill_id: uuid.UUID,
    data: SkillCreate,
    actor: User = Depends(require_permission("skills.update")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[SkillRead]:
    row = await service.update(
        session, Skill, skill_id, data, "Skill", actor_id=actor.id
    )
    return ApiResponse[SkillRead](
        message="Skill updated successfully", data=SkillRead.model_validate(row)
    )


@router.patch("/{skill_id}/status", response_model=ApiResponse[SkillRead])
async def update_catalog_status(
    skill_id: uuid.UUID,
    data: CatalogStatusUpdate,
    actor: User = Depends(require_permission("skills.deactivate")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[SkillRead]:
    row = await service.set_status(
        session, Skill, skill_id, data.is_active, "Skill", actor_id=actor.id
    )
    return ApiResponse[SkillRead](
        message="Skill status updated successfully", data=SkillRead.model_validate(row)
    )


@router.delete("/{skill_id}", response_model=ApiResponse[None])
async def delete_catalog_record(
    skill_id: uuid.UUID,
    actor: User = Depends(require_permission("skills.delete")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[None]:
    await service.delete(session, Skill, skill_id, "Skill", actor_id=actor.id)
    return ApiResponse[None](message="Skill deleted successfully", data=None)
