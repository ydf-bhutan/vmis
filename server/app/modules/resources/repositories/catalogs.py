import uuid

from sqlalchemy import func, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.resources.models import ResourceCategory, VolunteerTerm
from app.shared import PaginationMeta, PaginationParams, paginate_statement


async def get_volunteer_term(
    session: AsyncSession, term_id: uuid.UUID, *, for_update: bool = False
) -> VolunteerTerm | None:
    statement = select(VolunteerTerm).where(VolunteerTerm.id == term_id)
    if for_update:
        statement = statement.with_for_update()
    return await session.scalar(statement)


async def find_volunteer_term_by_name(
    session: AsyncSession, name: str, exclude_id: uuid.UUID | None = None
) -> VolunteerTerm | None:
    statement = select(VolunteerTerm).where(
        func.lower(VolunteerTerm.name) == name.lower()
    )
    if exclude_id is not None:
        statement = statement.where(VolunteerTerm.id != exclude_id)
    return await session.scalar(statement)


async def list_volunteer_terms(
    session: AsyncSession,
    pagination: PaginationParams,
    search: str | None,
    is_active: bool | None,
    sort_by: str,
    sort_order: str,
) -> tuple[list[VolunteerTerm], PaginationMeta]:
    statement = select(VolunteerTerm)
    if search:
        pattern = f"%{search.strip()}%"
        statement = statement.where(
            or_(
                VolunteerTerm.name.ilike(pattern),
                VolunteerTerm.description.ilike(pattern),
            )
        )
    if is_active is not None:
        statement = statement.where(VolunteerTerm.is_active.is_(is_active))
    sort_columns = {
        "name": VolunteerTerm.name,
        "duration_years": VolunteerTerm.duration_years,
        "status": VolunteerTerm.is_active,
        "created_at": VolunteerTerm.created_at,
    }
    sort_column = sort_columns[sort_by]
    statement = statement.order_by(
        sort_column.desc() if sort_order == "desc" else sort_column.asc(),
        VolunteerTerm.id,
    )
    return await paginate_statement(session, statement, pagination)


async def volunteer_term_has_users(session: AsyncSession, name: str) -> bool:
    """Return whether a profile still references this name-based catalog value."""
    return bool(
        await session.scalar(
            text(
                "SELECT EXISTS ("
                "SELECT 1 FROM user_profiles "
                "WHERE lower(volunteer_term) = lower(:name) "
                "UNION ALL SELECT 1 FROM volunteer_profiles v LEFT JOIN volunteer_terms t ON t.id=v.volunteer_term_id "
                "WHERE lower(t.name)=lower(:name) OR lower(v.volunteer_term)=lower(:name)"
                ")"
            ),
            {"name": name},
        )
    )


async def get_resource_category(
    session: AsyncSession, category_id: uuid.UUID, *, for_update: bool = False
) -> ResourceCategory | None:
    statement = select(ResourceCategory).where(ResourceCategory.id == category_id)
    if for_update:
        statement = statement.with_for_update()
    return await session.scalar(statement)


async def find_resource_category_by_name(
    session: AsyncSession, name: str, exclude_id: uuid.UUID | None = None
) -> ResourceCategory | None:
    statement = select(ResourceCategory).where(
        func.lower(ResourceCategory.name) == name.lower()
    )
    if exclude_id is not None:
        statement = statement.where(ResourceCategory.id != exclude_id)
    return await session.scalar(statement)


async def list_resource_categories(
    session: AsyncSession,
    pagination: PaginationParams,
    search: str | None,
    is_active: bool | None,
    sort_by: str,
    sort_order: str,
) -> tuple[list[ResourceCategory], PaginationMeta]:
    statement = select(ResourceCategory)
    if search:
        pattern = f"%{search.strip()}%"
        statement = statement.where(
            or_(
                ResourceCategory.name.ilike(pattern),
                ResourceCategory.description.ilike(pattern),
            )
        )
    if is_active is not None:
        statement = statement.where(ResourceCategory.is_active.is_(is_active))
    sort_columns = {
        "name": ResourceCategory.name,
        "status": ResourceCategory.is_active,
        "created_at": ResourceCategory.created_at,
    }
    sort_column = sort_columns[sort_by]
    statement = statement.order_by(
        sort_column.desc() if sort_order == "desc" else sort_column.asc(),
        ResourceCategory.id,
    )
    return await paginate_statement(session, statement, pagination)
