import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.permissions.services import require_permission
from app.modules.resources.schemas import (
    ResourceStatusUpdate,
    VolunteerTermCreate,
    VolunteerTermRead,
    VolunteerTermUpdate,
)
from app.modules.resources.services import (
    create_volunteer_term,
<<<<<<< HEAD
=======
    delete_volunteer_term,
>>>>>>> c8258302e926441acf716cc57c2b398f40821d0c
    get_volunteer_term,
    get_volunteer_terms,
    set_volunteer_term_status,
    update_volunteer_term,
)
from app.modules.users.models import User
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    pagination_params,
)

router = APIRouter(prefix="/api/v1/volunteer-terms", tags=["volunteer terms"])


@router.get("", response_model=PaginatedApiResponse[VolunteerTermRead])
async def list_terms(
    _: User = Depends(require_permission("volunteer_terms.read")),
    session: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
    search: str | None = Query(default=None, max_length=255),
    is_active: bool | None = None,
    sort_by: Literal["name", "duration_years", "status", "created_at"] = "name",
    sort_order: Literal["asc", "desc"] = "asc",
) -> PaginatedApiResponse[VolunteerTermRead]:
    terms, meta = await get_volunteer_terms(
        session, pagination, search, is_active, sort_by, sort_order
    )
    return PaginatedApiResponse[VolunteerTermRead](
        message="Volunteer terms retrieved successfully",
        data=[VolunteerTermRead.model_validate(term) for term in terms],
        meta=meta,
    )


@router.get("/{term_id}", response_model=ApiResponse[VolunteerTermRead])
async def retrieve_term(
    term_id: uuid.UUID,
    _: User = Depends(require_permission("volunteer_terms.read")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[VolunteerTermRead]:
    term = await get_volunteer_term(session, term_id)
    return ApiResponse[VolunteerTermRead](
        message="Volunteer term retrieved successfully",
        data=VolunteerTermRead.model_validate(term),
    )


@router.post(
    "",
    response_model=ApiResponse[VolunteerTermRead],
    status_code=status.HTTP_201_CREATED,
)
async def post_term(
    data: VolunteerTermCreate,
    _: User = Depends(require_permission("volunteer_terms.create")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[VolunteerTermRead]:
    term = await create_volunteer_term(session, data)
    return ApiResponse[VolunteerTermRead](
        message="Volunteer term created successfully",
        data=VolunteerTermRead.model_validate(term),
    )


@router.put("/{term_id}", response_model=ApiResponse[VolunteerTermRead])
async def put_term(
    term_id: uuid.UUID,
    data: VolunteerTermUpdate,
    _: User = Depends(require_permission("volunteer_terms.update")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[VolunteerTermRead]:
    term = await update_volunteer_term(session, term_id, data)
    return ApiResponse[VolunteerTermRead](
        message="Volunteer term updated successfully",
        data=VolunteerTermRead.model_validate(term),
    )


@router.patch("/{term_id}/status", response_model=ApiResponse[VolunteerTermRead])
async def patch_term_status(
    term_id: uuid.UUID,
    data: ResourceStatusUpdate,
    _: User = Depends(require_permission("volunteer_terms.deactivate")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[VolunteerTermRead]:
    term = await set_volunteer_term_status(session, term_id, data.is_active)
    return ApiResponse[VolunteerTermRead](
        message="Volunteer term status updated successfully",
        data=VolunteerTermRead.model_validate(term),
    )
<<<<<<< HEAD
=======


@router.delete("/{term_id}", response_model=ApiResponse[None])
async def remove_term(
    term_id: uuid.UUID,
    _: User = Depends(require_permission("volunteer_terms.delete")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[None]:
    await delete_volunteer_term(session, term_id)
    return ApiResponse[None](message="Volunteer term deleted successfully", data=None)
>>>>>>> c8258302e926441acf716cc57c2b398f40821d0c
