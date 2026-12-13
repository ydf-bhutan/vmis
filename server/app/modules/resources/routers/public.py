"""Anonymous, explicitly published resources; no private management projection."""

import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.files.routers.dependencies import get_file_service
from app.modules.files.services.files import FileService
from app.modules.resources import repositories as repo
from app.modules.resources.schemas import (
    PublicResourceDownload,
    PublicResourceRead,
    PublicResourceSummary,
    ReferenceRead,
)
from app.modules.resources.services import resources as service
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    pagination_params,
)

router = APIRouter(prefix="/api/v1/public/resources", tags=["public-resources"])


@router.get("", response_model=PaginatedApiResponse[PublicResourceSummary])
async def list_public_resources(
    pagination: PaginationParams = Depends(pagination_params),
    search: str | None = Query(None, max_length=200),
    category_id: uuid.UUID | None = None,
    category_name: str | None = Query(None, max_length=100),
    material_type: Literal["DOCUMENTS", "VIDEOS", "ANY"] | None = None,
    sort_by: Literal["name", "resource_date", "created_at"] = "created_at",
    sort_order: Literal["asc", "desc"] = "desc",
    db: AsyncSession = Depends(get_db),
):
    rows, meta = await repo.list_rows(
        db,
        pagination,
        manage=False,
        role_ids=set(),
        public_only=True,
        search=search,
        status=None,
        category_id=category_id,
        category_name=category_name,
        material_type=material_type,
        sort_by=sort_by,
        sort_order=sort_order,
    )
    return PaginatedApiResponse(
        data=[service.public_summary(row) for row in rows], meta=meta
    )


@router.get("/categories", response_model=PaginatedApiResponse[ReferenceRead])
async def list_public_categories(
    pagination: PaginationParams = Depends(pagination_params),
    db: AsyncSession = Depends(get_db),
):
    rows, meta = await repo.list_visible_categories(
        db,
        pagination,
        manage=False,
        role_ids=set(),
        public_only=True,
    )
    return PaginatedApiResponse(
        data=[ReferenceRead(id=row.id, name=row.name) for row in rows],
        meta=meta,
    )


@router.get("/{resource_id}", response_model=ApiResponse[PublicResourceRead])
async def get_public_resource(
    resource_id: uuid.UUID, db: AsyncSession = Depends(get_db)
):
    return ApiResponse(data=await service.public_read(db, resource_id))


@router.get(
    "/{resource_id}/attachments/{attachment_id}",
    response_model=ApiResponse[PublicResourceDownload],
)
async def download_public_attachment(
    resource_id: uuid.UUID,
    attachment_id: uuid.UUID,
    files: FileService = Depends(get_file_service),
):
    return ApiResponse(
        data=await service.public_download(files, resource_id, attachment_id)
    )


@router.get(
    "/{resource_id}/attachments/{attachment_id}/preview",
    response_model=ApiResponse[PublicResourceDownload],
)
async def preview_public_attachment(
    resource_id: uuid.UUID,
    attachment_id: uuid.UUID,
    files: FileService = Depends(get_file_service),
):
    return ApiResponse(
        data=await service.public_preview(files, resource_id, attachment_id)
    )
