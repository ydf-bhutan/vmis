"""Anonymous, explicitly published resources; no private management projection."""

import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.read_cache import CacheSlot, ReadCacheDependency, cached_read
from app.db.session import get_db
from app.modules.files.routers.dependencies import get_file_service
from app.modules.files.services.files import FileService
from app.modules.resources.repositories import resources as repo
from app.modules.resources.schemas.resource import (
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
    cache: ReadCacheDependency,
    pagination: PaginationParams = Depends(pagination_params),
    search: str | None = Query(None, max_length=200),
    category_id: uuid.UUID | None = None,
    material_type: Literal["DOCUMENTS", "VIDEOS", "PLATFORMS", "ANY"] | None = None,
    sort_by: Literal["name", "resource_date", "created_at"] = "created_at",
    sort_order: Literal["asc", "desc"] = "desc",
    db: AsyncSession = Depends(get_db),
):
    model = PaginatedApiResponse[PublicResourceSummary]

    async def load() -> PaginatedApiResponse[PublicResourceSummary]:
        rows, meta = await repo.list_rows(
            db,
            pagination,
            manage=False,
            role_ids=set(),
            public_only=True,
            search=search,
            status=None,
            category_id=category_id,
            material_type=material_type,
            sort_by=sort_by,
            sort_order=sort_order,
        )
        return model(data=[service.public_summary(row) for row in rows], meta=meta)

    slot = (
        CacheSlot(
            "resources",
            f"browse-{pagination.page_size}-{material_type or 'all'}",
            ttl=120,
        )
        if pagination.page == 1
        and pagination.page_size in (12, 20)
        and not search
        and category_id is None
        and sort_by == "created_at"
        and sort_order == "desc"
        else None
    )
    return await cached_read(cache, db, slot, model, load)


@router.get("/categories", response_model=PaginatedApiResponse[ReferenceRead])
async def list_public_categories(
    cache: ReadCacheDependency,
    pagination: PaginationParams = Depends(pagination_params),
    db: AsyncSession = Depends(get_db),
):
    model = PaginatedApiResponse[ReferenceRead]

    async def load() -> PaginatedApiResponse[ReferenceRead]:
        rows, meta = await repo.list_visible_categories(
            db, pagination, manage=False, role_ids=set(), public_only=True
        )
        return model(
            data=[ReferenceRead(id=row.id, name=row.name) for row in rows], meta=meta
        )

    slot = (
        CacheSlot("resources", "categories", ttl=120)
        if pagination.page == 1 and pagination.page_size == 20
        else None
    )
    return await cached_read(cache, db, slot, model, load)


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
    response: Response,
    files: FileService = Depends(get_file_service),
):
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        data=await service.public_download(
            files, resource_id, attachment_id, preview=True
        )
    )
