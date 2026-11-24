from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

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
    search: str | None = Query(default=None, max_length=150),
    pagination: PaginationParams = Depends(pagination_params),
    db: AsyncSession = Depends(get_db),
):
    rows, meta = await list_qualifications(db, pagination, search=search, active=True)
    return {"data": rows, "meta": meta}
