"""Shared success response and page-based pagination contracts."""

import math
from collections.abc import Iterable
from typing import Any, Literal

from fastapi import Query
from pydantic import BaseModel, Field
from sqlalchemy import RowMapping, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql import Select


class ApiResponse[T](BaseModel):
    """Standard successful API response envelope."""

    success: Literal[True] = True
    message: str | None = None
    data: T


class PaginationParams(BaseModel):
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


class PaginationMeta(BaseModel):
    page: int
    page_size: int
    total_items: int
    total_pages: int
    has_next: bool
    has_previous: bool


class PaginatedApiResponse[T](BaseModel):
    """Successful response envelope for a page of records."""

    success: Literal[True] = True
    message: str | None = None
    data: list[T]
    meta: PaginationMeta


def pagination_params(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
) -> PaginationParams:
    return PaginationParams(page=page, page_size=page_size)


async def paginate_statement[T](
    session: AsyncSession,
    statement: Select[tuple[T]],
    pagination: PaginationParams,
) -> tuple[list[T], PaginationMeta]:
    meta = await _pagination_meta(session, statement, pagination)
    result = await session.scalars(
        statement.offset(pagination.offset).limit(pagination.page_size)
    )
    return list(result.unique().all()), meta


async def paginate_mappings(
    session: AsyncSession, statement: Select, pagination: PaginationParams
) -> tuple[list[RowMapping], PaginationMeta]:
    meta = await _pagination_meta(session, statement, pagination)
    result = await session.execute(
        statement.offset(pagination.offset).limit(pagination.page_size)
    )
    return list(result.mappings().all()), meta


async def status_counts(
    session: AsyncSession, statement: Select, status: Any, statuses: Iterable[str]
) -> dict[str, int]:
    """How many records of a list have each of these statuses, in one query.

    Pass the statement the list itself starts from, so that both always cover the
    same records.
    """
    rows = (
        statement.order_by(None)
        .with_only_columns(status.label("status"), maintain_column_froms=True)
        .subquery()
    )
    counts: dict[str, int] = {
        value: count
        for value, count in await session.execute(
            select(rows.c.status, func.count()).group_by(rows.c.status)
        )
    }
    return {value: counts.get(value, 0) for value in statuses}


async def _pagination_meta(
    session: AsyncSession, statement: Select, pagination: PaginationParams
) -> PaginationMeta:
    count_statement = select(func.count()).select_from(
        statement.order_by(None).subquery()
    )
    total_items = await session.scalar(count_statement) or 0
    total_pages = math.ceil(total_items / pagination.page_size)
    return PaginationMeta(
        page=pagination.page,
        page_size=pagination.page_size,
        total_items=total_items,
        total_pages=total_pages,
        has_next=pagination.page < total_pages,
        has_previous=pagination.page > 1,
    )
