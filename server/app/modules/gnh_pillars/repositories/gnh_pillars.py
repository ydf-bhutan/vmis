import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.gnh_pillars.models import GNHPillar
from app.shared import PaginationMeta, PaginationParams, paginate_statement


async def list_gnh_pillars(
    session: AsyncSession,
    pagination: PaginationParams,
    search: str | None = None,
) -> tuple[list[GNHPillar], PaginationMeta]:

    statement = select(GNHPillar).order_by(GNHPillar.pillar_no)

    if search:
        keyword = f"%{search.strip()}%"

        statement = statement.where(
            or_(
                GNHPillar.name.ilike(keyword),
                GNHPillar.description.ilike(keyword),
            )
        )

    return await paginate_statement(
        session,
        statement,
        pagination,
    )


async def get_gnh_pillar_by_id(
    session: AsyncSession,
    gnh_pillar_id: uuid.UUID,
) -> GNHPillar | None:
    return await session.get(GNHPillar, gnh_pillar_id)


async def get_gnh_pillar_by_name(
    session: AsyncSession,
    name: str,
) -> GNHPillar | None:

    return await session.scalar(
        select(GNHPillar).where(
            func.lower(GNHPillar.name) == name.strip().lower()
        )
    )


async def get_next_pillar_no(
    session: AsyncSession,
) -> int:

    highest = await session.scalar(
        select(func.max(GNHPillar.pillar_no))
    )

    return (highest or 0) + 1
