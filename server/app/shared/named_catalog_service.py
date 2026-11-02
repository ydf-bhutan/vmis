"""Transactional catalog writes with database-backed uniqueness and row locking."""

import uuid
from typing import Any, Protocol

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.shared.named_catalogs import (
    Catalog,
    find_name,
    get_record,
)


class CatalogInput(Protocol):
    name: str
    description: str | None

    def model_dump(self) -> dict[str, Any]: ...


def sqlstate(exc: IntegrityError) -> str | None:
    return getattr(exc.orig, "sqlstate", None) or getattr(exc.orig, "pgcode", None)


async def retrieve(
    session: AsyncSession,
    model: type[Catalog],
    record_id: uuid.UUID,
    label: str,
    *,
    lock: bool = False,
) -> Catalog:
    row = await get_record(session, model, record_id, lock=lock)
    if row is None:
        raise HTTPException(404, f"{label} not found")
    return row


async def commit_name(session: AsyncSession, label: str) -> None:
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        if sqlstate(exc) == "23505":
            raise HTTPException(409, f"{label} name already exists") from exc
        raise


async def create(
    session: AsyncSession, model: type[Catalog], data: CatalogInput, label: str
) -> Catalog:
    if await find_name(session, model, data.name):
        raise HTTPException(409, f"{label} name already exists")
    row = model(**data.model_dump(), is_active=True)
    session.add(row)
    await commit_name(session, label)
    await session.refresh(row)
    return row


async def update(
    session: AsyncSession,
    model: type[Catalog],
    record_id: uuid.UUID,
    data: CatalogInput,
    label: str,
) -> Catalog:
    row = await retrieve(session, model, record_id, label, lock=True)
    if await find_name(session, model, data.name, exclude_id=row.id):
        raise HTTPException(409, f"{label} name already exists")
    row.name = data.name
    row.description = data.description
    await commit_name(session, label)
    await session.refresh(row)
    return row


async def set_status(
    session: AsyncSession,
    model: type[Catalog],
    record_id: uuid.UUID,
    active: bool,
    label: str,
) -> Catalog:
    row = await retrieve(session, model, record_id, label, lock=True)
    row.is_active = active
    await session.commit()
    await session.refresh(row)
    return row


async def delete(
    session: AsyncSession, model: type[Catalog], record_id: uuid.UUID, label: str
) -> None:
    row = await retrieve(session, model, record_id, label, lock=True)
    await session.delete(row)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        if sqlstate(exc) == "23503":
            raise HTTPException(
                409, f"{label} is in use; deactivate it instead"
            ) from exc
        raise
