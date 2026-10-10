"""Bounded catalog queries. Model and sort identifiers only come from application code."""

import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.event_types.models.event_type import EventType
from app.modules.occupations.models.occupation import Occupation
from app.modules.skills.models.skill import Skill
from app.shared import PaginationMeta, PaginationParams, paginate_statement

type Catalog = EventType | Skill | Occupation


async def get_record(
    session: AsyncSession,
    model: type[Catalog],
    record_id: uuid.UUID,
    *,
    lock: bool = False,
) -> Catalog | None:
    statement = select(model).where(model.id == record_id)
    return await session.scalar(statement.with_for_update() if lock else statement)


async def find_name(
    session: AsyncSession,
    model: type[Catalog],
    name: str,
    exclude_id: uuid.UUID | None = None,
) -> Catalog | None:
    statement = select(model).where(
        func.lower(func.btrim(model.name)) == name.strip().lower()
    )
    if exclude_id is not None:
        statement = statement.where(model.id != exclude_id)
    return await session.scalar(statement)


async def list_records[T: (EventType, Skill, Occupation)](
    session: AsyncSession,
    model: type[T],
    pagination: PaginationParams,
    search: str | None,
    is_active: bool | None,
    sort_by: str,
    sort_order: str,
) -> tuple[list[T], PaginationMeta]:
    statement = select(model)
    if search and search.strip():
        # Treat SQL LIKE metacharacters as literal user input.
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
    column = {
        "name": func.lower(model.name),
        "status": model.is_active,
        "created_at": model.created_at,
    }[sort_by]
    statement = statement.order_by(
        column.desc() if sort_order == "desc" else column.asc(), model.id
    )
    return await paginate_statement(session, statement, pagination)
