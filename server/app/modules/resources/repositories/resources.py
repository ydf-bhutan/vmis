import uuid
from typing import Literal

from sqlalchemy import asc, desc, exists, false, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.resource_categories.models import ResourceCategory
from app.modules.resources.models import Resource, ResourceRole
from app.shared import PaginationMeta, PaginationParams, paginate_statement


def eager(statement):
    return statement.options(
        selectinload(Resource.roles), selectinload(Resource.attachments)
    )


async def get(db: AsyncSession, identifier: uuid.UUID, *, lock: bool = False):
    statement = eager(select(Resource).where(Resource.id == identifier))
    if lock:
        statement = statement.with_for_update()
    return await db.scalar(statement.execution_options(populate_existing=True))


async def list_rows(
    db: AsyncSession,
    pagination: PaginationParams,
    *,
    manage: bool,
    role_ids: set[uuid.UUID],
    search: str | None,
    status: str | None,
    category_id: uuid.UUID | None,
    sort_by: Literal["name", "resource_date", "created_at"],
    sort_order: Literal["asc", "desc"],
) -> tuple[list[Resource], PaginationMeta]:
    statement = eager(select(Resource).join(ResourceCategory))
    if manage:
        if status:
            statement = statement.where(Resource.status == status)
    else:
        role_match = (
            exists().where(
                ResourceRole.resource_id == Resource.id,
                ResourceRole.role_id.in_(role_ids),
            )
            if role_ids
            else false()
        )
        statement = statement.where(
            Resource.status == "ACTIVE", or_(Resource.access_all.is_(True), role_match)
        )
    if category_id:
        statement = statement.where(Resource.resource_category_id == category_id)
    if search:
        escaped = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        pattern = f"%{escaped}%"
        statement = statement.where(
            or_(
                Resource.name.ilike(pattern, escape="\\"),
                ResourceCategory.name.ilike(pattern, escape="\\"),
            )
        )
    direction = asc if sort_order == "asc" else desc
    sort_column = {
        "name": func.lower(Resource.name),
        "resource_date": Resource.resource_date,
        "created_at": Resource.created_at,
    }[sort_by]
    statement = statement.order_by(direction(sort_column), desc(Resource.id))
    return await paginate_statement(db, statement, pagination)
