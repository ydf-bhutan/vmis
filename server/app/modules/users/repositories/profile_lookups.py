from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.skills.models import Skill
from app.shared import PaginationParams, paginate_statement
from app.shared.responses import PaginationMeta


async def active_skills(
    search: str,
    session: AsyncSession,
    pagination: PaginationParams,
) -> tuple[list[Skill], PaginationMeta]:
    statement = select(Skill).where(Skill.is_active.is_(True))
    if term := search.strip():
        statement = statement.where(Skill.name.icontains(term, autoescape=True))
    rows, meta = await paginate_statement(
        session, statement.order_by(Skill.name, Skill.id), pagination
    )
    return rows, meta
