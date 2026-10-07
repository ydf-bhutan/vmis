import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.focus_areas.models import FocusArea
from app.shared import PaginationMeta, PaginationParams, paginate_statement


async def list_focus_areas(
    session: AsyncSession,
    pagination: PaginationParams,
    search: str | None = None,
) -> tuple[list[FocusArea], PaginationMeta]:

    statement = select(FocusArea).order_by(FocusArea.name)

    if search:
        keyword = f"%{search.strip()}%"

        statement = statement.where(
            or_(
                FocusArea.name.ilike(keyword),
                FocusArea.description.ilike(keyword),
            )
        )

    return await paginate_statement(
        session,
        statement,
        pagination,
    )


async def get_focus_area_by_id(
    session: AsyncSession,
    focus_area_id: uuid.UUID,
) -> FocusArea | None:
    return await session.get(FocusArea, focus_area_id)


async def get_focus_area_by_name(
    session: AsyncSession,
    name: str,
) -> FocusArea | None:

    return await session.scalar(
        select(FocusArea).where(
            func.lower(FocusArea.name) == name.strip().lower()
        )
    )
