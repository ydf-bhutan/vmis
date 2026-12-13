from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.read_cache import CacheSlot, ReadCacheDependency, cached_read
from app.db.session import get_db
from app.modules.qualifications.repositories.qualifications import list_qualifications
from app.modules.qualifications.schemas.qualification import QualificationRead
from app.shared import (
    PaginatedApiResponse,
    PaginationParams,
    pagination_params,
)

router = APIRouter(prefix="/api/v1/public", tags=["registration catalogs (public)"])


@router.get("/qualifications", response_model=PaginatedApiResponse[QualificationRead])
async def qualifications(
    cache: ReadCacheDependency,
    search: str | None = Query(default=None, max_length=150),
    pagination: PaginationParams = Depends(pagination_params),
    db: AsyncSession = Depends(get_db),
):
    model = PaginatedApiResponse[QualificationRead]

    async def load() -> PaginatedApiResponse[QualificationRead]:
        rows, meta = await list_qualifications(
            db, pagination, search=search, active=True
        )
        return model(
            data=[QualificationRead.model_validate(row) for row in rows], meta=meta
        )

    slot = (
        CacheSlot("qualifications", "browse", ttl=300)
        if pagination.page == 1 and pagination.page_size == 20 and not search
        else None
    )
    return await cached_read(cache, db, slot, model, load)
