import uuid

from sqlalchemy import exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.locations.models import Location, LocationType
from app.modules.organizations.models import Organization, OrganizationMembership
from app.modules.roles.models import Role, RolePermission, UserRole
from app.modules.users.models import User, UserProfile, UserStatus
from app.modules.volunteers.models import VolunteerProfile
from app.shared import PaginationMeta, PaginationParams, paginate_statement


async def find_duplicate(
    session: AsyncSession,
    email: str,
    username: str | None,
    *,
    exclude_user_id: uuid.UUID | None = None,
) -> User | None:
    duplicate_conditions = [func.lower(User.email) == email.lower()]
    if username is not None:
        duplicate_conditions.append(func.lower(User.username) == username.lower())
    statement = select(User).where(
        User.deleted_at.is_(None), or_(*duplicate_conditions)
    )
    if exclude_user_id is not None:
        statement = statement.where(User.id != exclude_user_id)
    return await session.scalar(statement)


async def find_user_by_cid(
    session: AsyncSession,
    cid: str,
    *,
    exclude_user_id: uuid.UUID | None = None,
) -> User | None:
    statement = (
        select(User)
        .join(UserProfile, UserProfile.user_id == User.id)
        .where(UserProfile.cid == cid)
    )
    if exclude_user_id is not None:
        statement = statement.where(User.id != exclude_user_id)
    return await session.scalar(statement)


async def get_user_by_email_for_update(
    session: AsyncSession, email: str
) -> User | None:
    return await session.scalar(
        select(User)
        .where(User.deleted_at.is_(None), func.lower(User.email) == email.lower())
        .with_for_update()
    )


async def get_user_by_id(session: AsyncSession, user_id: uuid.UUID) -> User | None:
    return await session.get(User, user_id)


async def get_volunteer_motivation(
    session: AsyncSession, user_id: uuid.UUID
) -> str | None:
    return await session.scalar(
        select(VolunteerProfile.motivation).where(VolunteerProfile.user_id == user_id)
    )


def managed_user_loads():
    return (
        selectinload(User.profile),
        selectinload(User.roles)
        .selectinload(UserRole.role)
        .selectinload(Role.permissions)
        .selectinload(RolePermission.permission),
    )


async def get_managed_user(
    session: AsyncSession,
    user_id: uuid.UUID,
    *,
    for_update: bool = False,
    include_deleted: bool = False,
) -> User | None:
    statement = select(User).where(User.id == user_id).options(*managed_user_loads())
    if not include_deleted:
        statement = statement.where(User.deleted_at.is_(None))
    if for_update:
        statement = statement.with_for_update().execution_options(
            populate_existing=True
        )
    return await session.scalar(statement)


async def list_managed_users(
    session: AsyncSession,
    pagination: PaginationParams,
    search: str | None,
    user_status: UserStatus | None,
    role_id: uuid.UUID | None,
    dzongkhag: str | None,
    organization: str | None,
    sort_by: str,
    sort_order: str,
    *,
    scoped_ids: list[uuid.UUID] | None = None,
) -> tuple[list[User], PaginationMeta]:
    statement = (
        select(User).where(User.deleted_at.is_(None)).options(*managed_user_loads())
    )
    if scoped_ids is not None:
        statement = statement.where(User.id.in_(scoped_ids))
    if search or dzongkhag is not None or organization is not None:
        statement = statement.join(UserProfile, UserProfile.user_id == User.id)
    if search:
        pattern = f"%{search.strip().lower()}%"
        statement = statement.where(
            or_(
                func.lower(User.email).like(pattern),
                func.lower(
                    func.coalesce(
                        UserProfile.full_name,
                        func.concat_ws(
                            " ",
                            UserProfile.first_name,
                            UserProfile.middle_name,
                            UserProfile.last_name,
                        ),
                    )
                ).like(pattern),
                func.lower(UserProfile.cid).like(pattern),
                func.lower(UserProfile.phone).like(pattern),
            )
        )
    if user_status is not None:
        statement = statement.where(User.status == user_status)
    if role_id is not None:
        statement = statement.join(UserRole, UserRole.user_id == User.id).where(
            UserRole.role_id == role_id
        )
    if dzongkhag is not None:
        roots = (
            select(Location.id)
            .join(LocationType, Location.location_type_id == LocationType.id)
            .where(
                LocationType.code == "DZONGKHAG",
                func.lower(Location.name) == dzongkhag.strip().lower(),
            )
            .cte("district_locations", recursive=True)
        )
        roots = roots.union_all(
            select(Location.id).join(roots, Location.parent_id == roots.c.id)
        )
        statement = statement.where(
            or_(
                UserProfile.location_id.in_(select(roots.c.id)),
                (UserProfile.location_id.is_(None))
                & (func.lower(UserProfile.dzongkhag) == dzongkhag.strip().lower()),
            )
        )
    if organization is not None:
        current_membership = exists(
            select(OrganizationMembership.id)
            .join(
                Organization, Organization.id == OrganizationMembership.organization_id
            )
            .where(
                OrganizationMembership.user_id == User.id,
                OrganizationMembership.is_primary.is_(True),
                OrganizationMembership.status.in_(["ACTIVE", "PENDING"]),
                func.lower(Organization.name) == organization.strip().lower(),
            )
        )
        history = exists(
            select(OrganizationMembership.id).where(
                OrganizationMembership.user_id == User.id
            )
        )
        statement = statement.where(
            or_(
                current_membership,
                (~history)
                & (
                    func.lower(UserProfile.organization) == organization.strip().lower()
                ),
            )
        )
    sort_columns = {
        "created_at": User.created_at,
        "email": User.email,
        "status": User.status,
    }
    sort_column = sort_columns[sort_by]
    statement = statement.order_by(
        sort_column.desc() if sort_order == "desc" else sort_column.asc(), User.id
    )
    return await paginate_statement(session, statement, pagination)
