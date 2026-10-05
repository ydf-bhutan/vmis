import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.lookups.models import (
    Country,
    Dzongkhag,
    Gewog,
    NamedLookupMixin,
    Organization,
    Village,
    VolunteerTerm,
)
from app.modules.lookups.schemas import ChildLookupRead, LookupRead
from app.modules.permissions.services import require_permission
from app.modules.users.models import User
from app.shared import ApiResponse

router = APIRouter(prefix="/api/v1", tags=["lookups"])


async def _active_rows(
    session: AsyncSession, model: type[NamedLookupMixin]
) -> list[LookupRead]:
    rows = list(
        (
            await session.scalars(
                select(model).where(model.is_active.is_(True)).order_by(model.name)
            )
        ).all()
    )
    return [LookupRead.model_validate(row) for row in rows]


@router.get("/countries", response_model=ApiResponse[list[LookupRead]])
async def countries(
    _: User = Depends(require_permission("users.read")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[LookupRead]]:
    return ApiResponse(
        message="Countries retrieved successfully",
        data=await _active_rows(session, Country),
    )


@router.get("/volunteer-terms", response_model=ApiResponse[list[LookupRead]])
async def volunteer_terms(
    _: User = Depends(require_permission("users.read")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[LookupRead]]:
    return ApiResponse(
        message="Volunteer terms retrieved successfully",
        data=await _active_rows(session, VolunteerTerm),
    )


@router.get("/organizations", response_model=ApiResponse[list[LookupRead]])
async def organizations(
    _: User = Depends(require_permission("users.read")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[LookupRead]]:
    return ApiResponse(
        message="Organizations retrieved successfully",
        data=await _active_rows(session, Organization),
    )


@router.get("/dzongkhags", response_model=ApiResponse[list[LookupRead]])
async def dzongkhags(
    _: User = Depends(require_permission("users.read")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[LookupRead]]:
    return ApiResponse(
        message="Dzongkhags retrieved successfully",
        data=await _active_rows(session, Dzongkhag),
    )


@router.get("/gewogs", response_model=ApiResponse[list[ChildLookupRead]])
async def gewogs(
    dzongkhag_id: uuid.UUID = Query(),
    _: User = Depends(require_permission("users.read")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[ChildLookupRead]]:
    rows = (
        await session.scalars(
            select(Gewog)
            .where(Gewog.is_active.is_(True), Gewog.dzongkhag_id == dzongkhag_id)
            .order_by(Gewog.name)
        )
    ).all()
    return ApiResponse(
        message="Gewogs retrieved successfully",
        data=[
            ChildLookupRead(id=row.id, name=row.name, parent_id=row.dzongkhag_id)
            for row in rows
        ],
    )


@router.get("/villages", response_model=ApiResponse[list[ChildLookupRead]])
async def villages(
    gewog_id: uuid.UUID = Query(),
    _: User = Depends(require_permission("users.read")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[ChildLookupRead]]:
    rows = (
        await session.scalars(
            select(Village)
            .where(Village.is_active.is_(True), Village.gewog_id == gewog_id)
            .order_by(Village.name)
        )
    ).all()
    return ApiResponse(
        message="Villages retrieved successfully",
        data=[
            ChildLookupRead(id=row.id, name=row.name, parent_id=row.gewog_id)
            for row in rows
        ],
    )
