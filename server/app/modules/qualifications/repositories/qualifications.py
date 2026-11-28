import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.qualifications.models.qualification import Qualification
from app.shared import PaginationMeta, PaginationParams, paginate_statement


async def list_qualifications(
    db: AsyncSession,
    pagination: PaginationParams,
    search: str | None = None,
    active: bool | None = None,
    sort_order: str = "asc",
) -> tuple[list[Qualification], PaginationMeta]:
    statement = select(Qualification)
    term = search.strip() if search else ""
    if term:
        statement = statement.where(
            func.lower(Qualification.name).contains(term.lower(), autoescape=True)
        )
    if active is not None:
        statement = statement.where(Qualification.is_active.is_(active))
    return await paginate_statement(
        db,
        statement.order_by(
            Qualification.name.desc()
            if sort_order == "desc"
            else Qualification.name.asc(),
            Qualification.id,
        ),
        pagination,
    )


async def get(
    db: AsyncSession, identifier: uuid.UUID, *, lock: bool = False
) -> Qualification | None:
    statement = (
        select(Qualification)
        .where(Qualification.id == identifier)
        .execution_options(populate_existing=True)
    )
    return await db.scalar(statement.with_for_update() if lock else statement)


async def by_name(db: AsyncSession, name: str) -> Qualification | None:
    return await db.scalar(
        select(Qualification).where(
            func.lower(func.btrim(Qualification.name)) == name.strip().lower()
        )
    )
