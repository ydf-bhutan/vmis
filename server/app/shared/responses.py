"""Shared success response and page-based pagination contracts."""

import math
from typing import Generic, Literal, TypeVar

from fastapi import Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql import Select

T = TypeVar("T")


class ApiResponse(BaseModel, Generic[T]):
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


class PaginatedApiResponse(BaseModel, Generic[T]):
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


async def paginate_statement(
    session: AsyncSession,
    statement: Select[tuple[T]],
    pagination: PaginationParams,
) -> tuple[list[T], PaginationMeta]:
    count_statement = select(func.count()).select_from(
        statement.order_by(None).subquery()
    )
    total_items = await session.scalar(count_statement) or 0
    result = await session.scalars(
        statement.offset(pagination.offset).limit(pagination.page_size)
    )
    total_pages = math.ceil(total_items / pagination.page_size)
    meta = PaginationMeta(
        page=pagination.page,
        page_size=pagination.page_size,
        total_items=total_items,
        total_pages=total_pages,
        has_next=pagination.page < total_pages,
        has_previous=pagination.page > 1,
    )
    return list(result.unique().all()), meta
