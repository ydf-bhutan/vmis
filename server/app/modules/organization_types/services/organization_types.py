import uuid

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.organization_types.models import OrganizationType
from app.modules.organization_types.repositories import (
    find_organization_type_by_name,
    list_organization_types,
)
from app.modules.organization_types.repositories import (
    get_organization_type as find_organization_type,
)
from app.modules.organization_types.schemas import (
    OrganizationTypeCreate,
    OrganizationTypeUpdate,
)
from app.shared import PaginationMeta, PaginationParams


async def get_organization_types(
    session: AsyncSession,
    pagination: PaginationParams,
    search: str | None,
    is_active: bool | None,
    sort_by: str,
    sort_order: str,
) -> tuple[list[OrganizationType], PaginationMeta]:
    return await list_organization_types(
        session, pagination, search, is_active, sort_by, sort_order
    )


async def get_organization_type(
    session: AsyncSession, type_id: uuid.UUID
) -> OrganizationType:
    record = await find_organization_type(session, type_id)
    if record is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Organization type not found")
    return record


async def create_organization_type(
    session: AsyncSession, data: OrganizationTypeCreate
) -> OrganizationType:
    if await find_organization_type_by_name(session, data.name):
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Organization type name already exists"
        )
    record = OrganizationType(**data.model_dump(), is_active=True)
    session.add(record)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Organization type name already exists"
        ) from exc
    await session.refresh(record)
    return record


async def update_organization_type(
    session: AsyncSession, type_id: uuid.UUID, data: OrganizationTypeUpdate
) -> OrganizationType:
    record = await find_organization_type(session, type_id, for_update=True)
    if record is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Organization type not found")
    if await find_organization_type_by_name(session, data.name, exclude_id=record.id):
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Organization type name already exists"
        )
    record.name = data.name
    record.description = data.description
    if data.is_active is not None:
        record.is_active = data.is_active
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Organization type name already exists"
        ) from exc
    await session.refresh(record)
    return record


async def set_organization_type_status(
    session: AsyncSession, type_id: uuid.UUID, is_active: bool
) -> OrganizationType:
    record = await find_organization_type(session, type_id, for_update=True)
    if record is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Organization type not found")
    record.is_active = is_active
    await session.commit()
    await session.refresh(record)
    return record


async def delete_organization_type(session: AsyncSession, type_id: uuid.UUID) -> None:
    record = await find_organization_type(session, type_id, for_update=True)
    if record is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Organization type not found")
    await session.delete(record)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "This organization type cannot be deleted because it is in use.",
        ) from exc
