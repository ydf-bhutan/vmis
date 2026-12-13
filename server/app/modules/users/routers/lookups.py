"""Dashboard adapters over the authoritative registration catalogs."""

import uuid

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.locations.models import Country, Location, LocationType
from app.modules.organizations.models import Organization
from app.modules.permissions.services import require_permission
from app.modules.roles.models import Role
from app.modules.users.models import User, UserStatus
from app.modules.users.repositories.users import list_user_options
from app.modules.users.schemas.lookups import (
    AssignableRoleRead,
    ChildLookupRead,
    LookupRead,
    UserOption,
)
from app.modules.users.services.management_scope import area_ids
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    pagination_params,
)

router = APIRouter(prefix="/api/v1", tags=["dashboard lookups"])


@router.get(
    "/lookups/users",
    response_model=PaginatedApiResponse[UserOption],
    response_model_exclude_unset=True,
)
async def user_options(
    response: Response,
    search: str | None = Query(None, max_length=255),
    status: UserStatus | None = None,
    include_avatar: bool = False,
    actor: User = Depends(require_permission("users.read")),
    session: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
):
    rows, meta = await list_user_options(
        session,
        pagination,
        search=search,
        status=status,
        scoped_location_ids=await area_ids(session, actor),
        include_avatar=include_avatar,
    )
    response.headers["Cache-Control"] = "no-store"
    return {"success": True, "data": rows, "meta": meta}


@router.get("/lookups/roles", response_model=ApiResponse[list[AssignableRoleRead]])
async def assignable_roles(
    actor: User = Depends(require_permission("roles.assign")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[AssignableRoleRead]]:
    statement = select(Role).where(
        Role.is_active.is_(True),
        Role.code.not_in({"CLUSTER_COORDINATOR", "DZONGKHAG_COORDINATOR", "VOLUNTEER"}),
    )
    if await area_ids(session, actor) is not None:
        statement = statement.where(Role.code == "USER")
    rows = (await session.scalars(statement.order_by(Role.name, Role.id))).all()
    return ApiResponse(data=[AssignableRoleRead.model_validate(row) for row in rows])


@router.get("/countries", response_model=ApiResponse[list[LookupRead]])
async def countries(
    _: User = Depends(require_permission("users.read")),
    session: AsyncSession = Depends(get_db),
):
    rows = await session.scalars(
        select(Country).where(Country.is_active.is_(True)).order_by(Country.name)
    )
    return ApiResponse(data=[LookupRead.model_validate(row) for row in rows])


@router.get("/lookups/organizations", response_model=ApiResponse[list[LookupRead]])
async def organizations(
    _: User = Depends(require_permission("users.read")),
    session: AsyncSession = Depends(get_db),
):
    rows = await session.scalars(
        select(Organization)
        .where(Organization.status == "ACTIVE")
        .order_by(Organization.name, Organization.id)
    )
    return ApiResponse(data=[LookupRead.model_validate(row) for row in rows])


async def _areas(session, code, parent=None):
    statement = (
        select(Location)
        .join(LocationType, Location.location_type_id == LocationType.id)
        .join(Country, Location.country_id == Country.id)
        .where(
            Location.is_active.is_(True),
            LocationType.is_active.is_(True),
            Country.is_active.is_(True),
            Country.is_bhutan.is_(True),
            LocationType.code == code,
        )
    )
    if parent is not None:
        statement = statement.where(Location.parent_id == parent)
    return (await session.scalars(statement.order_by(Location.name))).all()


@router.get("/dzongkhags", response_model=ApiResponse[list[LookupRead]])
async def dzongkhags(
    _: User = Depends(require_permission("users.read")),
    session: AsyncSession = Depends(get_db),
):
    return ApiResponse(
        data=[
            LookupRead.model_validate(row) for row in await _areas(session, "DZONGKHAG")
        ]
    )


@router.get("/gewogs", response_model=ApiResponse[list[ChildLookupRead]])
async def gewogs(
    dzongkhag_id: uuid.UUID = Query(),
    _: User = Depends(require_permission("users.read")),
    session: AsyncSession = Depends(get_db),
):
    return ApiResponse(
        data=[
            ChildLookupRead(id=row.id, name=row.name, parent_id=row.parent_id)
            for row in await _areas(session, "GEWOG", dzongkhag_id)
        ]
    )


@router.get("/chiwogs", response_model=ApiResponse[list[ChildLookupRead]])
async def chiwogs(
    gewog_id: uuid.UUID = Query(),
    _: User = Depends(require_permission("users.read")),
    session: AsyncSession = Depends(get_db),
):
    return ApiResponse(
        data=[
            ChildLookupRead(id=row.id, name=row.name, parent_id=row.parent_id)
            for row in await _areas(session, "CHIWOG", gewog_id)
        ]
    )
