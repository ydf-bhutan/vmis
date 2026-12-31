import uuid

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.services.capture import capture
from app.modules.resource_categories.models.resource_category import ResourceCategory
from app.modules.resource_categories.repositories import (
    find_resource_category_by_name,
    list_resource_categories,
)
from app.modules.resource_categories.repositories import (
    get_resource_category as find_resource_category,
)
from app.modules.resource_categories.schemas.resource_category import (
    ResourceCategoryCreate,
    ResourceCategoryUpdate,
)
from app.modules.users.models import User
from app.shared import PaginationMeta, PaginationParams


async def get_resource_categories(
    session: AsyncSession,
    pagination: PaginationParams,
    search: str | None,
    is_active: bool | None,
    sort_by: str,
    sort_order: str,
) -> tuple[list[ResourceCategory], PaginationMeta]:
    return await list_resource_categories(
        session, pagination, search, is_active, sort_by, sort_order
    )


async def get_resource_category(
    session: AsyncSession, category_id: uuid.UUID
) -> ResourceCategory:
    category = await find_resource_category(session, category_id)
    if category is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Resource category not found")
    return category


async def create_resource_category(
    session: AsyncSession,
    data: ResourceCategoryCreate,
    *,
    actor: User | None = None,
) -> ResourceCategory:
    if await find_resource_category_by_name(session, data.name):
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Resource category name already exists"
        )
    category = ResourceCategory(**data.model_dump(), is_active=True)
    session.add(category)
    try:
        if actor is not None:
            await session.flush()
            await capture(
                session,
                actor_user_id=actor.id,
                action="RESOURCE_CATEGORY_CREATED",
                entity_type="resource_category",
                entity_id=category.id,
                target={"name": category.name},
                changes={"name": category.name, "is_active": category.is_active},
            )
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Resource category name already exists"
        ) from exc
    await session.refresh(category, attribute_names=["updated_at"])
    return category


async def update_resource_category(
    session: AsyncSession,
    category_id: uuid.UUID,
    data: ResourceCategoryUpdate,
    *,
    actor: User | None = None,
) -> ResourceCategory:
    category = await find_resource_category(session, category_id, for_update=True)
    if category is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Resource category not found")
    if await find_resource_category_by_name(session, data.name, exclude_id=category.id):
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Resource category name already exists"
        )
    previous = {"name": category.name, "is_active": category.is_active}
    description_changed = category.description != data.description
    category.name = data.name
    category.description = data.description
    if data.is_active is not None:
        category.is_active = data.is_active
    current = {"name": category.name, "is_active": category.is_active}
    differing = [key for key in previous if previous[key] != current[key]]
    changed_fields = sorted(
        [*differing, *(["description"] if description_changed else [])]
    )
    try:
        if actor is not None and changed_fields:
            await capture(
                session,
                actor_user_id=actor.id,
                action="RESOURCE_CATEGORY_UPDATED",
                entity_type="resource_category",
                entity_id=category.id,
                target={"name": category.name},
                changes={
                    "changed_fields": changed_fields,
                    "before": {key: previous[key] for key in differing},
                    "after": {key: current[key] for key in differing},
                },
            )
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Resource category name already exists"
        ) from exc
    await session.refresh(category, attribute_names=["updated_at"])
    return category


async def set_resource_category_status(
    session: AsyncSession,
    category_id: uuid.UUID,
    is_active: bool,
    *,
    actor: User | None = None,
) -> ResourceCategory:
    category = await find_resource_category(session, category_id, for_update=True)
    if category is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Resource category not found")
    previous = category.is_active
    category.is_active = is_active
    if actor is not None and previous != is_active:
        await capture(
            session,
            actor_user_id=actor.id,
            action="RESOURCE_CATEGORY_STATUS_UPDATED",
            entity_type="resource_category",
            entity_id=category.id,
            target={"name": category.name},
            changes={
                "before": {"is_active": previous},
                "after": {"is_active": is_active},
            },
        )
    await session.commit()
    await session.refresh(category, attribute_names=["updated_at"])
    return category


async def delete_resource_category(
    session: AsyncSession,
    category_id: uuid.UUID,
    *,
    actor: User | None = None,
) -> None:
    category = await find_resource_category(session, category_id, for_update=True)
    if category is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Resource category not found")
    if actor is not None:
        await capture(
            session,
            actor_user_id=actor.id,
            action="RESOURCE_CATEGORY_DELETED",
            entity_type="resource_category",
            entity_id=category.id,
            target={"name": category.name},
            changes={
                "before": {"name": category.name, "is_active": category.is_active}
            },
        )
    await session.delete(category)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "This resource category cannot be deleted because it is in use.",
        ) from exc
