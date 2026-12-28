"""Transactional catalog writes with database-backed uniqueness and row locking."""

import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any, Protocol

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.shared.catalog_audit import catalog_state, record_catalog_change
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


@asynccontextmanager
async def write(session: AsyncSession, label: str) -> AsyncIterator[None]:
    """Commit the change with its audit event, or roll both back."""
    try:
        yield
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        if sqlstate(exc) == "23505":
            raise HTTPException(409, f"{label} name already exists") from exc
        if sqlstate(exc) == "23503":
            raise HTTPException(
                409, f"{label} is in use; deactivate it instead"
            ) from exc
        raise
    except BaseException:
        await session.rollback()
        raise


async def create(
    session: AsyncSession,
    model: type[Catalog],
    data: CatalogInput,
    label: str,
    *,
    actor_id: uuid.UUID,
) -> Catalog:
    if await find_name(session, model, data.name):
        raise HTTPException(409, f"{label} name already exists")
    row = model(**data.model_dump(), is_active=True)
    async with write(session, label):
        session.add(row)
        await session.flush()
        await record_catalog_change(session, row, actor_id, "CREATED")
    await session.refresh(row)
    return row


async def update(
    session: AsyncSession,
    model: type[Catalog],
    record_id: uuid.UUID,
    data: CatalogInput,
    label: str,
    *,
    actor_id: uuid.UUID,
) -> Catalog:
    row = await retrieve(session, model, record_id, label, lock=True)
    if await find_name(session, model, data.name, exclude_id=row.id):
        raise HTTPException(409, f"{label} name already exists")
    before = catalog_state(row)
    async with write(session, label):
        row.name = data.name
        row.description = data.description
        await record_catalog_change(session, row, actor_id, "UPDATED", before=before)
    await session.refresh(row)
    return row


async def set_status(
    session: AsyncSession,
    model: type[Catalog],
    record_id: uuid.UUID,
    active: bool,
    label: str,
    *,
    actor_id: uuid.UUID,
) -> Catalog:
    row = await retrieve(session, model, record_id, label, lock=True)
    before = catalog_state(row)
    async with write(session, label):
        row.is_active = active
        await record_catalog_change(
            session, row, actor_id, "STATUS_UPDATED", before=before
        )
    await session.refresh(row)
    return row


async def delete(
    session: AsyncSession,
    model: type[Catalog],
    record_id: uuid.UUID,
    label: str,
    *,
    actor_id: uuid.UUID,
) -> None:
    row = await retrieve(session, model, record_id, label, lock=True)
    async with write(session, label):
        await record_catalog_change(session, row, actor_id, "DELETED")
        await session.delete(row)
