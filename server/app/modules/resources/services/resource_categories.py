import uuid

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.resources.models import ResourceCategory
from app.modules.resources.repositories import (
    find_resource_category_by_name,
    list_resource_categories,
)
from app.modules.resources.repositories import (
    get_resource_category as find_resource_category,
)
from app.modules.resources.schemas import ResourceCategoryCreate, ResourceCategoryUpdate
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
    session: AsyncSession, data: ResourceCategoryCreate
) -> ResourceCategory:
    if await find_resource_category_by_name(session, data.name):
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Resource category name already exists"
        )
    category = ResourceCategory(**data.model_dump(), is_active=True)
    session.add(category)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Resource category name already exists"
        ) from exc
<<<<<<< HEAD
=======
    await session.refresh(category, attribute_names=["updated_at"])
>>>>>>> c8258302e926441acf716cc57c2b398f40821d0c
    return category


async def update_resource_category(
    session: AsyncSession, category_id: uuid.UUID, data: ResourceCategoryUpdate
) -> ResourceCategory:
    category = await find_resource_category(session, category_id, for_update=True)
    if category is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Resource category not found")
    if await find_resource_category_by_name(session, data.name, exclude_id=category.id):
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Resource category name already exists"
        )
    category.name = data.name
    category.description = data.description
    if data.is_active is not None:
        category.is_active = data.is_active
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Resource category name already exists"
        ) from exc
<<<<<<< HEAD
=======
    await session.refresh(category, attribute_names=["updated_at"])
>>>>>>> c8258302e926441acf716cc57c2b398f40821d0c
    return category


async def set_resource_category_status(
    session: AsyncSession, category_id: uuid.UUID, is_active: bool
) -> ResourceCategory:
    category = await find_resource_category(session, category_id, for_update=True)
    if category is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Resource category not found")
    category.is_active = is_active
    await session.commit()
<<<<<<< HEAD
    return category
=======
    await session.refresh(category, attribute_names=["updated_at"])
    return category


async def delete_resource_category(
    session: AsyncSession, category_id: uuid.UUID
) -> None:
    category = await find_resource_category(session, category_id, for_update=True)
    if category is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Resource category not found")
    await session.delete(category)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "This resource category cannot be deleted because it is in use.",
        ) from exc
>>>>>>> c8258302e926441acf716cc57c2b398f40821d0c
