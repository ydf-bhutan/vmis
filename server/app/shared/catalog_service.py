"""Reusable persistence operations for simple named catalog modules."""

import re
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.shared import PaginationParams, paginate_statement
from app.shared.catalog_audit import catalog_state, record_catalog_change
from app.shared.catalog_limits import CATALOG_NAME_MAX_LENGTH


async def list_records(
    session: AsyncSession,
    model: type[Any],
    pagination: PaginationParams,
    *,
    search: str | None,
    is_active: bool | None,
    sort_by: str,
    sort_order: str,
):
    statement = select(model)
    if search and search.strip():
        escaped = (
            search.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        )
        pattern = f"%{escaped}%"
        statement = statement.where(
            or_(
                model.name.ilike(pattern, escape="\\"),
                model.description.ilike(pattern, escape="\\"),
            )
        )
    if is_active is not None:
        statement = statement.where(model.is_active.is_(is_active))
    columns = {
        "name": func.lower(model.name),
        "status": model.is_active,
        "created_at": getattr(model, "created_at", model.name),
    }
    order_column = columns[sort_by]
    statement = statement.order_by(
        order_column.desc() if sort_order == "desc" else order_column.asc(), model.id
    )
    return await paginate_statement(session, statement, pagination)


async def get_record(
    session: AsyncSession,
    model: type[Any],
    record_id: uuid.UUID,
    label: str,
    *,
    lock: bool = False,
):
    statement = select(model).where(model.id == record_id)
    row = await session.scalar(statement.with_for_update() if lock else statement)
    if row is None:
        raise HTTPException(404, f"{label} not found")
    return row


@asynccontextmanager
async def _write(session: AsyncSession, label: str) -> AsyncIterator[None]:
    """Commit the change with its audit event, or roll both back."""
    try:
        yield
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        state = getattr(exc.orig, "sqlstate", None) or getattr(exc.orig, "pgcode", None)
        if state == "23505":
            raise HTTPException(409, f"{label} already exists") from exc
        if state == "23503":
            raise HTTPException(
                409, f"{label} is in use; deactivate it instead"
            ) from exc
        raise
    except BaseException:
        await session.rollback()
        raise


async def create_record(
    session: AsyncSession,
    model: type[Any],
    data: Any,
    label: str,
    *,
    actor_id: uuid.UUID,
):
    if len(data.name) > CATALOG_NAME_MAX_LENGTH:
        raise HTTPException(
            422, f"{label} name must be {CATALOG_NAME_MAX_LENGTH} characters or fewer"
        )
    if await session.scalar(
        select(model.id).where(func.lower(func.btrim(model.name)) == data.name.lower())
    ):
        raise HTTPException(409, f"{label} name already exists")
    values = data.model_dump()
    if hasattr(model, "code"):
        code = re.sub(r"[^A-Z0-9]+", "_", data.name.upper()).strip("_")
        if not code or not code[0].isalpha():
            code = f"CAT_{code}"
        code = code[:50].rstrip("_") or "CATALOG_ITEM"
        if await session.scalar(
            select(model.id).where(func.lower(model.code) == code.lower())
        ):
            raise HTTPException(409, f"{label} already exists")
        values["code"] = code
    row = model(**values, is_active=True)
    async with _write(session, label):
        session.add(row)
        await session.flush()
        await record_catalog_change(session, row, actor_id, "CREATED")
    await session.refresh(row)
    return row


async def update_record(
    session: AsyncSession,
    model: type[Any],
    record_id: uuid.UUID,
    data: Any,
    label: str,
    *,
    actor_id: uuid.UUID,
):
    if len(data.name) > CATALOG_NAME_MAX_LENGTH:
        raise HTTPException(
            422, f"{label} name must be {CATALOG_NAME_MAX_LENGTH} characters or fewer"
        )
    row = await get_record(session, model, record_id, label, lock=True)
    duplicate = await session.scalar(
        select(model.id).where(
            func.lower(func.btrim(model.name)) == data.name.lower(),
            model.id != record_id,
        )
    )
    if duplicate:
        raise HTTPException(409, f"{label} name already exists")
    before = catalog_state(row)
    async with _write(session, label):
        row.name = data.name
        row.description = data.description
        await record_catalog_change(session, row, actor_id, "UPDATED", before=before)
    await session.refresh(row)
    return row


async def update_status(
    session: AsyncSession,
    model: type[Any],
    record_id: uuid.UUID,
    is_active: bool,
    label: str,
    *,
    actor_id: uuid.UUID,
):
    row = await get_record(session, model, record_id, label, lock=True)
    before = catalog_state(row)
    async with _write(session, label):
        row.is_active = is_active
        await record_catalog_change(
            session, row, actor_id, "STATUS_UPDATED", before=before
        )
    await session.refresh(row)
    return row


async def delete_record(
    session: AsyncSession,
    model: type[Any],
    record_id: uuid.UUID,
    label: str,
    *,
    actor_id: uuid.UUID,
) -> None:
    row = await get_record(session, model, record_id, label, lock=True)
    async with _write(session, label):
        await record_catalog_change(session, row, actor_id, "DELETED")
        await session.delete(row)
