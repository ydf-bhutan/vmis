"""Router factory for domain-owned catalog models and schemas."""

import uuid
from typing import Any, Literal, TypeVar

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, ConfigDict, StrictBool
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.permissions.services import require_permission
from app.modules.users.models import User
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    catalog_service,
    pagination_params,
)

ReadSchema = TypeVar("ReadSchema", bound=BaseModel)


def make_catalog_router[ReadSchema: BaseModel](
    model: type[Any],
    *,
    path: str,
    label: str,
    permission: str,
    create_schema: type[BaseModel],
    read_schema: type[ReadSchema],
) -> APIRouter:
    router = APIRouter(prefix=f"/api/v1/{path}", tags=[path.replace("-", " ")])

    @router.get("", response_model=PaginatedApiResponse[read_schema])  # type: ignore[valid-type]  # Concrete schemas are bound by this factory.
    async def list_catalog(
        _: User = Depends(require_permission(f"{permission}.read")),
        session: AsyncSession = Depends(get_db),
        pagination: PaginationParams = Depends(pagination_params),
        search: str | None = Query(default=None, max_length=255),
        is_active: bool | None = None,
        sort_by: Literal["name", "status", "created_at"] = "name",
        sort_order: Literal["asc", "desc"] = "asc",
    ):
        rows, meta = await catalog_service.list_records(
            session,
            model,
            pagination,
            search=search,
            is_active=is_active,
            sort_by=sort_by,
            sort_order=sort_order,
        )
        return {
            "message": f"{label}s retrieved successfully",
            "data": [read_schema.model_validate(row) for row in rows],
            "meta": meta,
        }

    @router.get("/{record_id}", response_model=ApiResponse[read_schema])  # type: ignore[valid-type]  # Concrete schemas are bound by this factory.
    async def get_catalog_record(
        record_id: uuid.UUID,
        _: User = Depends(require_permission(f"{permission}.read")),
        session: AsyncSession = Depends(get_db),
    ):
        row = await catalog_service.get_record(session, model, record_id, label)
        return {
            "message": f"{label} retrieved successfully",
            "data": read_schema.model_validate(row),
        }

    @router.post(
        "",
        status_code=status.HTTP_201_CREATED,
        response_model=ApiResponse[read_schema],  # type: ignore[valid-type]  # Concrete schemas are bound by this factory.
    )
    async def create_catalog_record(
        data: create_schema,  # type: ignore[valid-type]  # Concrete schemas are bound by this factory.  # type: ignore[valid-type]  # Concrete schemas are bound by this factory.
        actor: User = Depends(require_permission(f"{permission}.create")),
        session: AsyncSession = Depends(get_db),
    ):
        row = await catalog_service.create_record(
            session, model, data, label, actor_id=actor.id
        )
        return {
            "message": f"{label} created successfully",
            "data": read_schema.model_validate(row),
        }

    @router.put("/{record_id}", response_model=ApiResponse[read_schema])  # type: ignore[valid-type]  # Concrete schemas are bound by this factory.
    async def update_catalog_record(
        record_id: uuid.UUID,
        data: create_schema,  # type: ignore[valid-type]  # Concrete schemas are bound by this factory.  # type: ignore[valid-type]  # Concrete schemas are bound by this factory.
        actor: User = Depends(require_permission(f"{permission}.update")),
        session: AsyncSession = Depends(get_db),
    ):
        row = await catalog_service.update_record(
            session, model, record_id, data, label, actor_id=actor.id
        )
        return {
            "message": f"{label} updated successfully",
            "data": read_schema.model_validate(row),
        }

    @router.patch("/{record_id}/status", response_model=ApiResponse[read_schema])  # type: ignore[valid-type]  # Concrete schemas are bound by this factory.
    async def update_catalog_status(
        record_id: uuid.UUID,
        data: CatalogStatusUpdate,
        actor: User = Depends(require_permission(f"{permission}.deactivate")),
        session: AsyncSession = Depends(get_db),
    ):
        row = await catalog_service.update_status(
            session, model, record_id, data.is_active, label, actor_id=actor.id
        )
        return {
            "message": f"{label} status updated successfully",
            "data": read_schema.model_validate(row),
        }

    @router.delete("/{record_id}", response_model=ApiResponse[None])
    async def delete_catalog_record(
        record_id: uuid.UUID,
        actor: User = Depends(require_permission(f"{permission}.delete")),
        session: AsyncSession = Depends(get_db),
    ):
        await catalog_service.delete_record(
            session, model, record_id, label, actor_id=actor.id
        )
        return ApiResponse[None](message=f"{label} deleted successfully", data=None)

    return router


class CatalogStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    is_active: StrictBool
