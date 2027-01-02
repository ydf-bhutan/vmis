import uuid
from typing import Any, Literal

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.modules.coordinators.services.scope import (
    area_scope,
    managed_membership_scope,
    membership_scope,
    organization_scope,
)
from app.modules.locations.models import Location
from app.modules.onboarding.services.common import WorkflowActor
from app.modules.organizations.models import (
    Organization,
    OrganizationMembership,
    OrganizationRegistrationRequest,
)
from app.modules.organizations.models import OrganizationMembership as Membership
from app.modules.users.models import User, UserProfile
from app.shared import PaginationParams, paginate_statement, status_counts
from app.shared.responses import PaginationMeta


async def coordinator_areas(
    actor: WorkflowActor,
    db: AsyncSession,
    pagination: PaginationParams,
) -> tuple[list[Location], PaginationMeta]:
    from app.modules.locations.models import Location

    rows, meta = await paginate_statement(
        db,
        select(Location)
        .where(Location.id.in_(area_scope(actor.user_id)), Location.is_active.is_(True))
        .order_by(Location.name, Location.id),
        pagination,
    )
    return rows, meta


# Memberships a person still sees on their own page.
CURRENT_STATUSES = ("PENDING", "REVISION_REQUIRED", "REJECTED", "ACTIVE")


# Statuses of people who have been members, unlike requests still under review.
MEMBER_STATUSES = frozenset({"ACTIVE", "INACTIVE", "LEFT", "REMOVED"})


async def has_own_organizations(db: AsyncSession, user_id: uuid.UUID) -> bool:
    """Whether My Organizations / Institutions has a membership or request to show."""
    return bool(
        await db.scalar(
            select(
                or_(
                    select(Membership.id)
                    .where(
                        Membership.user_id == user_id,
                        Membership.status.in_(CURRENT_STATUSES),
                    )
                    .exists(),
                    select(OrganizationRegistrationRequest.id)
                    .where(OrganizationRegistrationRequest.applicant_user_id == user_id)
                    .exists(),
                )
            )
        )
    )


async def find_own_organizations(
    search: str | None,
    status: str | None,
    actor: WorkflowActor,
    db: AsyncSession,
    pagination: PaginationParams,
) -> tuple[list[Organization], dict[uuid.UUID, Membership], set[Any], PaginationMeta]:
    membership_id = (
        select(Membership.id)
        .where(
            Membership.user_id == actor.user_id,
            Membership.organization_id == Organization.id,
            Membership.status.in_(CURRENT_STATUSES),
        )
        .order_by(
            (Membership.status == "ACTIVE").desc(),
            Membership.created_at.desc(),
            Membership.id,
        )
        .limit(1)
        .correlate(Organization)
        .scalar_subquery()
    )
    coordinated = Organization.id.in_(organization_scope(actor.user_id))
    statement = select(Organization).where(or_(membership_id.is_not(None), coordinated))
    if search and search.strip():
        term = (
            search.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        )
        statement = statement.where(
            or_(
                Organization.name.ilike(f"%{term}%", escape="\\"),
                Organization.acronym.ilike(f"%{term}%", escape="\\"),
            )
        )
    if status:
        statement = statement.where(
            select(Membership.id)
            .where(
                Membership.user_id == actor.user_id,
                Membership.organization_id == Organization.id,
                Membership.id == membership_id,
                Membership.status == status,
            )
            .exists()
        )
    rows, meta = await paginate_statement(
        db, statement.order_by(Organization.name, Organization.id), pagination
    )
    ids = [row.id for row in rows]
    memberships = (
        (
            await db.scalars(
                select(Membership)
                .where(
                    Membership.user_id == actor.user_id,
                    Membership.organization_id.in_(ids),
                    Membership.status.in_(CURRENT_STATUSES),
                )
                .order_by(
                    (Membership.status == "ACTIVE").desc(),
                    Membership.created_at.desc(),
                    Membership.id,
                )
            )
        ).all()
        if ids
        else []
    )
    by_org: dict[uuid.UUID, Membership] = {}
    for membership in memberships:
        by_org.setdefault(membership.organization_id, membership)
    coordinated_ids = (
        set(
            (
                await db.scalars(
                    organization_scope(actor.user_id).where(Organization.id.in_(ids))
                )
            ).all()
        )
        if ids
        else set()
    )
    return rows, by_org, coordinated_ids, meta


async def find_own_memberships(
    current: bool | None,
    status: Literal[
        "PENDING",
        "REVISION_REQUIRED",
        "REJECTED",
        "ACTIVE",
        "INACTIVE",
        "LEFT",
        "REMOVED",
    ]
    | None,
    search: str | None,
    actor: WorkflowActor,
    db: AsyncSession,
    pagination: PaginationParams,
) -> tuple[list[Membership], dict[Any, Any], PaginationMeta]:
    statement = select(Membership).where(Membership.user_id == actor.user_id)
    if current is not None:
        predicate = Membership.status.in_(
            ["PENDING", "REVISION_REQUIRED", "REJECTED", "ACTIVE"]
        )
        statement = statement.where(predicate if current else ~predicate)
    if status is not None:
        statement = statement.where(Membership.status == status)
    if search and search.strip():
        term = (
            search.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        )
        pattern = f"%{term}%"
        statement = statement.join(
            Organization, Organization.id == Membership.organization_id
        ).where(
            or_(
                Organization.name.ilike(pattern, escape="\\"),
                Organization.acronym.ilike(pattern, escape="\\"),
            )
        )
    rows, meta = await paginate_statement(
        db,
        statement.order_by(
            (Membership.status == "ACTIVE").desc(),
            Membership.is_primary.desc(),
            Membership.created_at.desc(),
            Membership.id,
        ),
        pagination,
    )
    names = {
        identifier: name
        for identifier, name in (
            await db.execute(
                select(Organization.id, Organization.name).where(
                    Organization.id.in_([row.organization_id for row in rows])
                )
            )
        ).all()
    }
    return rows, names, meta


def _scoped_memberships(
    actor: WorkflowActor,
    settings: Settings,
    statuses: tuple[str, ...],
    organization_id: uuid.UUID | None = None,
):
    """What a reviewer sees. Requests and members have different rules."""
    members = [status for status in statuses if status in MEMBER_STATUSES]
    requests = [status for status in statuses if status not in MEMBER_STATUSES]
    visible = []
    if members:
        visible.append(
            Membership.status.in_(members)
            & managed_membership_scope(actor, read_only=True)
        )
    if requests:
        visible.append(
            Membership.status.in_(requests)
            & membership_scope(actor, settings, read_only=True)
        )
    stmt = (
        select(Membership)
        .join(User, User.id == Membership.user_id)
        .where(User.deleted_at.is_(None), or_(*visible))
    )
    if organization_id:
        stmt = stmt.where(Membership.organization_id == organization_id)
    return stmt


async def scoped_membership_counts(
    organization_id: uuid.UUID | None,
    actor: WorkflowActor,
    db: AsyncSession,
    settings: Settings,
) -> dict[str, int]:
    statuses = ("PENDING", "REVISION_REQUIRED", "ACTIVE", "REJECTED")
    return await status_counts(
        db,
        _scoped_memberships(actor, settings, statuses, organization_id),
        Membership.status,
        statuses,
    )


async def find_scoped_memberships(
    organization_id: uuid.UUID | None,
    search: str | None,
    status: Literal[
        "PENDING",
        "REVISION_REQUIRED",
        "REJECTED",
        "ACTIVE",
        "INACTIVE",
        "LEFT",
        "REMOVED",
    ],
    actor: WorkflowActor,
    db: AsyncSession,
    settings: Settings,
    pagination: PaginationParams,
) -> tuple[list[Membership], PaginationMeta]:
    stmt = _scoped_memberships(actor, settings, (status,), organization_id)
    if search and search.strip():
        term = (
            search.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        )
        pattern = f"%{term}%"
        stmt = stmt.outerjoin(UserProfile, UserProfile.user_id == User.id).where(
            or_(
                User.username.ilike(pattern, escape="\\"),
                User.email.ilike(pattern, escape="\\"),
                func.concat_ws(
                    " ",
                    UserProfile.first_name,
                    UserProfile.last_name,
                ).ilike(pattern, escape="\\"),
            )
        )
    rows, meta = await paginate_statement(
        db,
        stmt.order_by(Membership.created_at.desc(), Membership.id.desc()),
        pagination,
    )
    return rows, meta


async def primary_membership(
    db: AsyncSession, user_id: uuid.UUID, *, active_only: bool = False
) -> OrganizationMembership | None:
    stmt = select(OrganizationMembership).where(
        OrganizationMembership.user_id == user_id,
        OrganizationMembership.is_primary.is_(True),
        OrganizationMembership.status.in_(
            ["ACTIVE"] if active_only else ["ACTIVE", "PENDING", "REVISION_REQUIRED"]
        ),
    )
    return await db.scalar(
        stmt.order_by(
            OrganizationMembership.created_at.desc(), OrganizationMembership.id
        )
    )
