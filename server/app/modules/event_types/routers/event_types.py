import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.event_types.models.event_type import EventType
from app.modules.event_types.schemas.named_catalog import (
    CatalogStatusUpdate,
    EventTypeCreate,
    EventTypeRead,
)
from app.modules.permissions.services import require_permission
from app.modules.users.models import User
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    pagination_params,
)
from app.shared import named_catalog_service as service
from app.shared.named_catalogs import list_records

router = APIRouter(prefix="/api/v1/event-types", tags=["event types"])


@router.get("", response_model=PaginatedApiResponse[EventTypeRead])
async def list_catalog(
    _: User = Depends(require_permission("event_types.read")),
    session: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
    search: str | None = Query(default=None, max_length=255),
    is_active: bool | None = None,
    sort_by: Literal["name", "status", "created_at"] = "name",
    sort_order: Literal["asc", "desc"] = "asc",
) -> PaginatedApiResponse[EventTypeRead]:
    rows, meta = await list_records(
        session, EventType, pagination, search, is_active, sort_by, sort_order
    )
    return PaginatedApiResponse[EventTypeRead](
        message="Event types retrieved successfully",
        data=[EventTypeRead.model_validate(row) for row in rows],
        meta=meta,
    )


@router.get("/{event_type_id}", response_model=ApiResponse[EventTypeRead])
async def get_catalog_record(
    event_type_id: uuid.UUID,
    _: User = Depends(require_permission("event_types.read")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventTypeRead]:
    row = await service.retrieve(session, EventType, event_type_id, "Event type")
    return ApiResponse[EventTypeRead](
        message="Event type retrieved successfully",
        data=EventTypeRead.model_validate(row),
    )


@router.post(
    "", response_model=ApiResponse[EventTypeRead], status_code=status.HTTP_201_CREATED
)
async def create_catalog_record(
    data: EventTypeCreate,
    actor: User = Depends(require_permission("event_types.create")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventTypeRead]:
    row = await service.create(
        session, EventType, data, "Event type", actor_id=actor.id
    )
    return ApiResponse[EventTypeRead](
        message="Event type created successfully",
        data=EventTypeRead.model_validate(row),
    )


@router.put("/{event_type_id}", response_model=ApiResponse[EventTypeRead])
async def update_catalog_record(
    event_type_id: uuid.UUID,
    data: EventTypeCreate,
    actor: User = Depends(require_permission("event_types.update")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventTypeRead]:
    row = await service.update(
        session, EventType, event_type_id, data, "Event type", actor_id=actor.id
    )
    return ApiResponse[EventTypeRead](
        message="Event type updated successfully",
        data=EventTypeRead.model_validate(row),
    )


@router.patch("/{event_type_id}/status", response_model=ApiResponse[EventTypeRead])
async def update_catalog_status(
    event_type_id: uuid.UUID,
    data: CatalogStatusUpdate,
    actor: User = Depends(require_permission("event_types.deactivate")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventTypeRead]:
    row = await service.set_status(
        session,
        EventType,
        event_type_id,
        data.is_active,
        "Event type",
        actor_id=actor.id,
    )
    return ApiResponse[EventTypeRead](
        message="Event type status updated successfully",
        data=EventTypeRead.model_validate(row),
    )


@router.delete("/{event_type_id}", response_model=ApiResponse[None])
async def delete_catalog_record(
    event_type_id: uuid.UUID,
    actor: User = Depends(require_permission("event_types.delete")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[None]:
    await service.delete(
        session, EventType, event_type_id, "Event type", actor_id=actor.id
    )
    return ApiResponse[None](message="Event type deleted successfully", data=None)
