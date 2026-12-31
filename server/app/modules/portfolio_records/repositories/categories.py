from typing import Any

from sqlalchemy import func, select
from sqlalchemy.engine import ScalarResult
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.onboarding.services.common import WorkflowActor
from app.modules.portfolio_records.models import AchievementCategory as Category
from app.modules.portfolio_records.models import PortfolioRecord as Record
from app.shared import PaginationParams, paginate_statement
from app.shared.responses import PaginationMeta

COUNTED = ("PENDING", "REVISION_REQUIRED", "APPROVED", "PUBLISHED")


async def category_usage(
    actor: WorkflowActor,
    db: AsyncSession,
) -> tuple[ScalarResult[Category], dict[Any, Any]]:
    rows = await db.scalars(
        select(Category).where(Category.is_active.is_(True)).order_by(Category.name)
    )
    used = {
        key: count
        for key, count in (
            (
                await db.execute(
                    select(Record.category_id, func.count(Record.id))
                    .where(
                        Record.user_id == actor.user_id,
                        Record.status.in_(COUNTED),
                    )
                    .group_by(Record.category_id)
                )
            ).all()
        )
    }
    return rows, used


async def search_categories(
    search: str,
    pagination: PaginationParams,
    db: AsyncSession,
) -> tuple[list[Category], PaginationMeta]:
    statement = select(Category)
    if search.strip():
        statement = statement.where(
            Category.name.icontains(search.strip(), autoescape=True)
        )
    rows, meta = await paginate_statement(
        db, statement.order_by(Category.name, Category.id), pagination
    )
    return rows, meta
