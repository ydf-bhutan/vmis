import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.read_cache import ReadCacheDependency
from app.db.session import get_db
from app.modules.locations.repositories import location_repository as locations
from app.modules.locations.repositories import location_type_repository as types
from app.modules.locations.schemas.location import LocationPathResponse, LocationSummary
from app.modules.locations.schemas.location_type import LocationHierarchy
from app.modules.locations.schemas.network import (
    DzongkhagNetworkDetail,
    NetworkOverview,
)
from app.modules.locations.services import (
    location_service,
    network_service,
)
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    pagination_params,
)

router = APIRouter(prefix="/api/v1/locations", tags=["locations (public)"])


@router.get("/network", response_model=ApiResponse[NetworkOverview])
async def network_overview(
    cache: ReadCacheDependency, session: AsyncSession = Depends(get_db)
):
    return {"data": (await network_service.snapshot(session, cache)).overview}


@router.get(
    "/network/{dzongkhag_id}", response_model=ApiResponse[DzongkhagNetworkDetail]
)
async def network_dzongkhag(
    dzongkhag_id: uuid.UUID,
    cache: ReadCacheDependency,
    session: AsyncSession = Depends(get_db),
):
    snapshot = await network_service.snapshot(session, cache)
    district = snapshot.districts.get(dzongkhag_id)
    if district is None:
        raise HTTPException(404, "Dzongkhag network data is unavailable")
    return {"data": district}


@router.get("/hierarchy", response_model=ApiResponse[LocationHierarchy])
async def hierarchy(session: AsyncSession = Depends(get_db)):
    return {
        "data": {
            "types": await types.ordered(session),
            "parent_rules": await types.rules(session, active_only=True),
        }
    }


@router.get("/roots", response_model=PaginatedApiResponse[LocationSummary])
async def roots(
    pagination: PaginationParams = Depends(pagination_params),
    session: AsyncSession = Depends(get_db),
):
    rows, meta = await locations.list_filtered(
        session, pagination, root_only=True, sort="sort_order"
    )
    return {"data": rows, "meta": meta}


@router.get("/areas", response_model=PaginatedApiResponse[LocationSummary])
async def areas(
    location_type_code: str | None = Query(None, max_length=50),
    pagination: PaginationParams = Depends(pagination_params),
    session: AsyncSession = Depends(get_db),
):
    rows, meta = await locations.list_filtered(
        session, pagination, type_code=location_type_code
    )
    return {"data": rows, "meta": meta}


@router.get("/search", response_model=ApiResponse[list[LocationSummary]])
async def search(
    q: str = Query(min_length=1, max_length=200),
    location_type_code: str | None = Query(None, max_length=50),
    parent_id: uuid.UUID | None = None,
    limit: int = Query(20, ge=1, le=100),
    session: AsyncSession = Depends(get_db),
):
    rows, _ = await locations.list_filtered(
        session,
        PaginationParams(page_size=limit),
        type_code=location_type_code,
        parent_id=parent_id,
        search=q,
    )
    return {"data": rows}


@router.get(
    "/{location_id}/children", response_model=PaginatedApiResponse[LocationSummary]
)
async def children(
    location_id: uuid.UUID,
    location_type_code: str | None = Query(None, max_length=50),
    search: str | None = Query(None, max_length=200),
    pagination: PaginationParams = Depends(pagination_params),
    session: AsyncSession = Depends(get_db),
):
    await location_service.get(session, location_id, active_only=True)
    rows, meta = await locations.list_filtered(
        session,
        pagination,
        parent_id=location_id,
        type_code=location_type_code,
        search=search,
        sort="sort_order",
    )
    return {"data": rows, "meta": meta}


@router.get("/{location_id}/path", response_model=ApiResponse[LocationPathResponse])
async def path(location_id: uuid.UUID, session: AsyncSession = Depends(get_db)):
    return {"data": await location_service.path(session, location_id)}
