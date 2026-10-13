import uuid

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.sdgs.models import SDG
from app.modules.sdgs.repositories import (
    find_sdg_by_name,
    find_sdg_by_number,
    get_next_sdg_number,
    list_sdgs,
)
from app.modules.sdgs.repositories import get_sdg as find_sdg
from app.modules.sdgs.schemas import SDGCreate, SDGUpdate
from app.shared import PaginationMeta, PaginationParams


async def get_sdgs(
    session: AsyncSession,
    pagination: PaginationParams,
    search: str | None,
    is_active: bool | None,
    sort_by: str,
    sort_order: str,
) -> tuple[list[SDG], PaginationMeta]:
    return await list_sdgs(session, pagination, search, is_active, sort_by, sort_order)


async def get_sdg(session: AsyncSession, sdg_id: uuid.UUID) -> SDG:
    sdg = await find_sdg(session, sdg_id)
    if sdg is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "SDG not found")
    return sdg


async def create_sdg(session: AsyncSession, data: SDGCreate) -> SDG:
    number = data.number or await get_next_sdg_number(session)
    if await find_sdg_by_number(session, number):
        raise HTTPException(status.HTTP_409_CONFLICT, "SDG number already exists")
    if await find_sdg_by_name(session, data.name):
        raise HTTPException(status.HTTP_409_CONFLICT, "SDG name already exists")
    sdg = SDG(**data.model_dump(exclude={"number"}), number=number, is_active=True)
    session.add(sdg)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "SDG number or name already exists"
        ) from exc
    await session.refresh(sdg, attribute_names=["updated_at"])
    return sdg


async def update_sdg(session: AsyncSession, sdg_id: uuid.UUID, data: SDGUpdate) -> SDG:
    sdg = await find_sdg(session, sdg_id, for_update=True)
    if sdg is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "SDG not found")
    number = data.number or sdg.number
    if await find_sdg_by_number(session, number, exclude_id=sdg.id):
        raise HTTPException(status.HTTP_409_CONFLICT, "SDG number already exists")
    if await find_sdg_by_name(session, data.name, exclude_id=sdg.id):
        raise HTTPException(status.HTTP_409_CONFLICT, "SDG name already exists")
    sdg.number = number
    sdg.name = data.name
    sdg.description = data.description
    if data.is_active is not None:
        sdg.is_active = data.is_active
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "SDG number or name already exists"
        ) from exc
    await session.refresh(sdg, attribute_names=["updated_at"])
    return sdg


async def set_sdg_status(
    session: AsyncSession, sdg_id: uuid.UUID, is_active: bool
) -> SDG:
    sdg = await find_sdg(session, sdg_id, for_update=True)
    if sdg is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "SDG not found")
    sdg.is_active = is_active
    await session.commit()
    await session.refresh(sdg, attribute_names=["updated_at"])
    return sdg


async def delete_sdg(session: AsyncSession, sdg_id: uuid.UUID) -> None:
    sdg = await find_sdg(session, sdg_id, for_update=True)
    if sdg is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "SDG not found")
    await session.delete(sdg)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "This SDG cannot be deleted because it is in use.",
        ) from exc
