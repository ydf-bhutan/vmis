import uuid
from typing import Any

from sqlalchemy import case, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from app.modules.locations.repositories.location_repository import hierarchy_cte
from app.modules.organizations.models import (
    Organization,
    OrganizationRegistrationRequest,
    OrganizationType,
)
from app.modules.users.repositories.users import undeleted_user_exists
from app.shared import PaginationParams, paginate_statement, status_counts
from app.shared.workflow_models import IdentityTimestamps


async def active_types(
    db: AsyncSession,
) -> list[OrganizationType]:
    rows = list(
        (
            await db.scalars(
                select(OrganizationType)
                .where(OrganizationType.is_active.is_(True))
                .order_by(OrganizationType.name, OrganizationType.id)
            )
        ).all()
    )
    return rows


async def get[T: IdentityTimestamps](
    db: AsyncSession, model: type[T], identifier: uuid.UUID, *, lock: bool = False
) -> T | None:
    stmt = (
        select(model)
        .where(model.id == identifier)
        .execution_options(populate_existing=True)
    )
    return await db.scalar(stmt.with_for_update() if lock else stmt)


async def duplicate(
    db: AsyncSession,
    name: str,
    type_id: uuid.UUID,
    location_id: uuid.UUID | None,
    *,
    exclude: uuid.UUID | None = None,
    country_id: uuid.UUID | None = None,
) -> Organization | None:
    conditions: list[ColumnElement[bool]] = [
        (Organization.organization_type_id == type_id)
        & (Organization.country_id == country_id)
        & (Organization.location_id == location_id)
        & (func.lower(func.btrim(Organization.name)) == name.strip().lower())
    ]
    stmt = select(Organization).where(or_(*conditions))
    if exclude:
        stmt = stmt.where(Organization.id != exclude)
    return await db.scalar(stmt)


def organization_statement(
    *,
    public: bool,
    search: str | None = None,
    type_id: uuid.UUID | None = None,
    type_code: str | None = None,
    location_id: uuid.UUID | None = None,
    status: str | None = None,
    country_id: uuid.UUID | None = None,
    include_descendants: bool = False,
    include_unlocated: bool = False,
    scope: ColumnElement[bool] | None = None,
):
    stmt = select(Organization).join(
        OrganizationType, OrganizationType.id == Organization.organization_type_id
    )
    if scope is not None:
        stmt = stmt.where(scope)
    if public:
        stmt = stmt.where(
            Organization.status == "ACTIVE", OrganizationType.is_active.is_(True)
        )
    elif status:
        stmt = stmt.where(Organization.status == status)
    for column, value in [
        (Organization.organization_type_id, type_id),
    ]:
        if value is not None:
            stmt = stmt.where(column == value)
    unknown = (Organization.location_id.is_(None)) & (Organization.country_id.is_(None))
    if country_id is not None:
        condition = Organization.country_id == country_id
        stmt = stmt.where(or_(condition, unknown) if include_unlocated else condition)
    if location_id is not None:
        condition = Organization.location_id == location_id
        if include_descendants:
            tree = hierarchy_cte(location_id)
            condition = Organization.location_id.in_(select(tree.c.id))
        stmt = stmt.where(or_(condition, unknown) if include_unlocated else condition)
    if type_code:
        stmt = stmt.where(OrganizationType.code == type_code.upper())
    term = search.strip().lower() if search else ""
    name = func.lower(func.btrim(Organization.name))
    ordering = []
    if term:
        stmt = stmt.where(
            or_(
                name.contains(term, autoescape=True),
                func.lower(Organization.acronym).contains(term, autoescape=True),
            )
        )
        ordering.append(
            case(
                (name == term, 0), (name.startswith(term, autoescape=True), 1), else_=2
            )
        )
    return stmt.order_by(*ordering, name, Organization.id)


async def organization_counts(
    db: AsyncSession, scope: ColumnElement[bool] | None
) -> dict[str, int]:
    return await status_counts(
        db,
        organization_statement(public=False, scope=scope),
        Organization.status,
        ("ACTIVE", "SUSPENDED", "ARCHIVED"),
    )


def _visible_requests(allowed_locations: list[uuid.UUID] | None):
    stmt = select(OrganizationRegistrationRequest).where(
        undeleted_user_exists(OrganizationRegistrationRequest.applicant_user_id)
    )
    if allowed_locations is not None:
        stmt = stmt.where(
            OrganizationRegistrationRequest.location_id.in_(allowed_locations)
        )
    return stmt


async def request_counts(
    db: AsyncSession, allowed_locations: list[uuid.UUID] | None
) -> dict[str, int]:
    return await status_counts(
        db,
        _visible_requests(allowed_locations),
        OrganizationRegistrationRequest.status,
        ("PENDING", "REVISION_REQUIRED", "APPROVED", "REJECTED"),
    )


async def requests_list(
    db: AsyncSession,
    pagination: PaginationParams,
    *,
    allowed_locations: list[uuid.UUID] | None = None,
    **filters: Any,
):
    stmt = _visible_requests(allowed_locations)
    for name in ("status", "organization_type_id", "location_id", "applicant_user_id"):
        if filters.get(name) is not None:
            stmt = stmt.where(
                getattr(OrganizationRegistrationRequest, name) == filters[name]
            )
    if filters.get("submitted_from"):
        stmt = stmt.where(
            OrganizationRegistrationRequest.submitted_at >= filters["submitted_from"]
        )
    if filters.get("submitted_to"):
        stmt = stmt.where(
            OrganizationRegistrationRequest.submitted_at <= filters["submitted_to"]
        )
    if filters.get("search"):
        stmt = stmt.where(
            or_(
                func.lower(OrganizationRegistrationRequest.organization_name).contains(
                    filters["search"].lower(), autoescape=True
                ),
                func.lower(OrganizationRegistrationRequest.acronym).contains(
                    filters["search"].lower(), autoescape=True
                ),
            )
        )
    return await paginate_statement(
        db,
        stmt.order_by(
            OrganizationRegistrationRequest.submitted_at.desc(),
            OrganizationRegistrationRequest.id,
        ),
        pagination,
    )
