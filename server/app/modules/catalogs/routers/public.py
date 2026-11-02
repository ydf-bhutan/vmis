from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.qualifications.repositories.qualifications import list_qualifications
from app.modules.qualifications.schemas.qualification import QualificationRead
from app.modules.volunteer_terms.models.volunteer_term import VolunteerTerm
from app.modules.volunteer_terms.schemas.volunteer_term import VolunteerTermRead
from app.shared import (
    PaginatedApiResponse,
    PaginationParams,
    paginate_statement,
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


@router.get("/volunteer-terms", response_model=PaginatedApiResponse[VolunteerTermRead])
async def terms(
    pagination: PaginationParams = Depends(pagination_params),
    db: AsyncSession = Depends(get_db),
):
    rows, meta = await paginate_statement(
        db,
        select(VolunteerTerm)
        .where(VolunteerTerm.is_active.is_(True))
        .order_by(VolunteerTerm.name, VolunteerTerm.id),
        pagination,
    )
    return {"data": rows, "meta": meta}
