import uuid
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.locations.repositories import location_repository as locations
from app.modules.locations.repositories import location_type_repository as types
from app.modules.locations.schemas.location import (
    LocationCreate,
    LocationMove,
    LocationResponse,
    LocationSummary,
    LocationTreeNode,
    LocationUpdate,
)
from app.modules.locations.schemas.location_type import (
    Category,
    LocationTypeCreate,
    LocationTypeResponse,
    LocationTypeUpdate,
    ParentRuleCreate,
    ParentRuleResponse,
)
from app.modules.locations.services import (
    deletion,
    location_service,
    location_type_service,
)
from app.modules.permissions.services.authorization import (
    has_permission,
    require_permission,
)
from app.modules.users.models import User
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    pagination_params,
)

router = APIRouter(prefix="/api/v1/admin/locations", tags=["locations (admin)"])
read_access = require_permission("locations.read")


async def inactive_access(session: AsyncSession, user: User, needed: bool) -> None:
    if needed and not await has_permission(session, user.id, "locations.read_inactive"):
        raise HTTPException(
            403, "Viewing inactive geography requires locations.read_inactive"
        )


@router.get("/types", response_model=PaginatedApiResponse[LocationTypeResponse])
async def list_types(
    category: Category | None = None,
    level_order: int | None = Query(None, ge=1, le=32767),
    is_active: bool | None = True,
    include_inactive: bool = False,
    search: str | None = Query(None, max_length=100),
    sort: Literal["name", "-name"] | None = None,
    user: User = Depends(read_access),
    pagination: PaginationParams = Depends(pagination_params),
    session: AsyncSession = Depends(get_db),
):
    await inactive_access(session, user, include_inactive or is_active is not True)
    rows, meta = await types.list_filtered(
        session,
        pagination,
        category=category,
        level_order=level_order,
        sort=sort,
        is_active=None if include_inactive else is_active,
        search=search,
    )
    return {"data": rows, "meta": meta}


@router.post(
    "/types", status_code=201, response_model=ApiResponse[LocationTypeResponse]
)
async def create_type(
    data: LocationTypeCreate,
    actor: User = Depends(require_permission("locations.types.create")),
    session: AsyncSession = Depends(get_db),
):
    return {
        "data": await location_type_service.create(session, data, actor_id=actor.id)
    }


@router.get("/types/{type_id}", response_model=ApiResponse[LocationTypeResponse])
async def get_type(
    type_id: uuid.UUID,
    user: User = Depends(read_access),
    session: AsyncSession = Depends(get_db),
):
    row = await location_type_service.get(session, type_id)
    await inactive_access(session, user, not row.is_active)
    return {"data": row}


@router.patch("/types/{type_id}", response_model=ApiResponse[LocationTypeResponse])
async def update_type(
    type_id: uuid.UUID,
    data: LocationTypeUpdate,
    actor: User = Depends(require_permission("locations.types.update")),
    session: AsyncSession = Depends(get_db),
):
    return {
        "data": await location_type_service.update(
            session, type_id, data, actor_id=actor.id
        )
    }


@router.delete("/types/{type_id}", response_model=ApiResponse[None])
async def delete_type(
    type_id: uuid.UUID,
    user: User = Depends(require_permission("locations.types.delete")),
    session: AsyncSession = Depends(get_db),
):
    await deletion.remove(session, "types", type_id, user.id)
    return {"data": None}


@router.post(
    "/types/{type_id}/activate", response_model=ApiResponse[LocationTypeResponse]
)
async def activate_type(
    type_id: uuid.UUID,
    actor: User = Depends(require_permission("locations.types.activate")),
    session: AsyncSession = Depends(get_db),
):
    return {
        "data": await location_type_service.set_active(
            session, type_id, True, actor_id=actor.id
        )
    }


@router.post(
    "/types/{type_id}/deactivate", response_model=ApiResponse[LocationTypeResponse]
)
async def deactivate_type(
    type_id: uuid.UUID,
    actor: User = Depends(require_permission("locations.types.deactivate")),
    session: AsyncSession = Depends(get_db),
):
    return {
        "data": await location_type_service.set_active(
            session, type_id, False, actor_id=actor.id
        )
    }


@router.get("/parent-rules", response_model=ApiResponse[list[ParentRuleResponse]])
async def list_rules(
    include_inactive: bool = False,
    user: User = Depends(read_access),
    session: AsyncSession = Depends(get_db),
):
    await inactive_access(session, user, include_inactive)
    return {"data": await types.rules(session, active_only=not include_inactive)}


@router.post(
    "/parent-rules", status_code=201, response_model=ApiResponse[ParentRuleResponse]
)
async def create_rule(
    data: ParentRuleCreate,
    actor: User = Depends(require_permission("locations.parent_rules.manage")),
    session: AsyncSession = Depends(get_db),
):
    return {
        "data": await location_type_service.create_rule(
            session, data, actor_id=actor.id
        )
    }


@router.delete(
    "/parent-rules/{parent_type_id}/{child_type_id}", response_model=ApiResponse[None]
)
async def remove_rule(
    parent_type_id: uuid.UUID,
    child_type_id: uuid.UUID,
    actor: User = Depends(require_permission("locations.parent_rules.manage")),
    session: AsyncSession = Depends(get_db),
):
    await location_type_service.remove_rule(
        session, parent_type_id, child_type_id, actor_id=actor.id
    )
    return {"data": None}


@router.get("", response_model=PaginatedApiResponse[LocationSummary])
async def list_locations(
    location_type_id: uuid.UUID | None = None,
    type_code: str | None = Query(None, max_length=50),
    parent_id: uuid.UUID | None = None,
    is_active: bool | None = True,
    include_inactive: bool = False,
    root_only: bool = False,
    search: str | None = Query(None, max_length=200),
    sort: Literal[
        "name", "-name", "sort_order", "-sort_order", "created_at", "-created_at"
    ] = "name",
    user: User = Depends(read_access),
    pagination: PaginationParams = Depends(pagination_params),
    session: AsyncSession = Depends(get_db),
):
    await inactive_access(session, user, include_inactive or is_active is not True)
    rows, meta = await locations.list_filtered(
        session,
        pagination,
        location_type_id=location_type_id,
        type_code=type_code,
        parent_id=parent_id,
        is_active=None if include_inactive else is_active,
        root_only=root_only,
        search=search,
        sort=sort,
    )
    return {"data": rows, "meta": meta}


@router.post("", status_code=201, response_model=ApiResponse[LocationResponse])
async def create_location(
    data: LocationCreate,
    actor: User = Depends(require_permission("locations.areas.create")),
    session: AsyncSession = Depends(get_db),
):
    return {"data": await location_service.create(session, data, actor_id=actor.id)}


@router.get("/tree", response_model=ApiResponse[list[LocationTreeNode]])
async def tree(
    root_id: uuid.UUID | None = None,
    max_depth: int = Query(3, ge=1, le=10),
    include_inactive: bool = False,
    user: User = Depends(read_access),
    session: AsyncSession = Depends(get_db),
):
    await inactive_access(session, user, include_inactive)
    return {
        "data": await location_service.tree(
            session,
            root_id=root_id,
            max_depth=max_depth,
            include_inactive=include_inactive,
        )
    }


@router.get("/{location_id}", response_model=ApiResponse[LocationResponse])
async def get_location(
    location_id: uuid.UUID,
    user: User = Depends(read_access),
    session: AsyncSession = Depends(get_db),
):
    row = await location_service.get(session, location_id)
    await inactive_access(session, user, not row.is_active)
    return {"data": row}


@router.patch("/{location_id}", response_model=ApiResponse[LocationResponse])
async def update_location(
    location_id: uuid.UUID,
    data: LocationUpdate,
    actor: User = Depends(require_permission("locations.areas.update")),
    session: AsyncSession = Depends(get_db),
):
    return {
        "data": await location_service.update(
            session, location_id, data, actor_id=actor.id
        )
    }


@router.delete("/{location_id}", response_model=ApiResponse[None])
async def delete_location(
    location_id: uuid.UUID,
    user: User = Depends(require_permission("locations.areas.delete")),
    session: AsyncSession = Depends(get_db),
):
    await deletion.remove(session, "areas", location_id, user.id)
    return {"data": None}


@router.post("/{location_id}/move", response_model=ApiResponse[LocationResponse])
async def move(
    location_id: uuid.UUID,
    data: LocationMove,
    actor: User = Depends(require_permission("locations.areas.move")),
    session: AsyncSession = Depends(get_db),
):
    return {
        "data": await location_service.move(
            session, location_id, data, actor_id=actor.id
        )
    }


@router.post("/{location_id}/activate", response_model=ApiResponse[LocationResponse])
async def activate(
    location_id: uuid.UUID,
    actor: User = Depends(require_permission("locations.areas.activate")),
    session: AsyncSession = Depends(get_db),
):
    return {
        "data": await location_service.set_active(
            session, location_id, True, actor_id=actor.id
        )
    }


@router.post("/{location_id}/deactivate", response_model=ApiResponse[LocationResponse])
async def deactivate(
    location_id: uuid.UUID,
    cascade: bool = False,
    actor: User = Depends(require_permission("locations.areas.deactivate")),
    session: AsyncSession = Depends(get_db),
):
    return {
        "data": await location_service.set_active(
            session, location_id, False, cascade=cascade, actor_id=actor.id
        )
    }


@router.get(
    "/{location_id}/children", response_model=PaginatedApiResponse[LocationSummary]
)
async def children(
    location_id: uuid.UUID,
    include_inactive: bool = False,
    type_code: str | None = Query(None, max_length=50),
    search: str | None = Query(None, max_length=200),
    user: User = Depends(read_access),
    pagination: PaginationParams = Depends(pagination_params),
    session: AsyncSession = Depends(get_db),
):
    await inactive_access(session, user, include_inactive)
    await location_service.get(session, location_id, active_only=not include_inactive)
    rows, meta = await locations.list_filtered(
        session,
        pagination,
        parent_id=location_id,
        type_code=type_code,
        search=search,
        is_active=None if include_inactive else True,
        sort="sort_order",
    )
    return {"data": rows, "meta": meta}


@router.get(
    "/{location_id}/descendants", response_model=ApiResponse[list[LocationSummary]]
)
async def descendants(
    location_id: uuid.UUID,
    max_depth: int = Query(3, ge=1, le=10),
    include_inactive: bool = False,
    user: User = Depends(read_access),
    session: AsyncSession = Depends(get_db),
):
    await inactive_access(session, user, include_inactive)
    nodes = await location_service.bounded_nodes(
        session,
        root_id=location_id,
        max_depth=max_depth,
        include_inactive=include_inactive,
    )
    return {"data": [n for n in nodes if n.id != location_id]}
