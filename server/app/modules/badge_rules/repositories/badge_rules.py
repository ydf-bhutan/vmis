import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import contains_eager

from app.modules.badge_rules.models.recognition_level import RecognitionLevel as Level
from app.modules.badge_rules.models.recognition_rule import RecognitionRule as Rule
from app.shared import PaginationMeta, PaginationParams, paginate_statement


def statement():
    return select(Rule).join(Rule.level).options(contains_eager(Rule.level))


async def get_rule(db: AsyncSession, rule_id: uuid.UUID, *, lock=False) -> Rule | None:
    query = (
        statement().where(Rule.id == rule_id).execution_options(populate_existing=True)
    )
    if lock:
        query = query.with_for_update(of=(Rule, Level))
    return await db.scalar(query)


async def list_rules(
    db: AsyncSession,
    pagination: PaginationParams,
    search: str | None,
    is_active: bool | None,
    eligible_user_type: str | None,
    measurement_type: str | None,
    award_method: str | None,
    sort_by: str,
    sort_order: str,
) -> tuple[list[Rule], PaginationMeta]:
    query = statement()
    if search and search.strip():
        escaped = (
            search.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        )
        query = query.where(
            or_(
                Level.name.ilike(f"%{escaped}%", escape="\\"),
                Level.description.ilike(f"%{escaped}%", escape="\\"),
            )
        )
    if is_active is not None:
        query = query.where(Rule.is_active.is_(is_active))
    for column, value in (
        (Rule.eligible_user_type, eligible_user_type),
        (Rule.measurement_type, measurement_type),
        (Rule.award_method, award_method),
    ):
        if value is not None:
            query = query.where(column == value)
    sort_column = {
        "name": func.lower(Level.name),
        "created_at": Rule.created_at,
        "status": Rule.is_active,
        "threshold_value": Rule.threshold_value,
        "effective_at": Rule.effective_at,
        "display_order": Level.display_order,
    }[sort_by]
    query = query.order_by(
        sort_column.desc().nulls_last()
        if sort_order == "desc"
        else sort_column.asc().nulls_last(),
        Rule.id,
    )
    return await paginate_statement(db, query, pagination)
