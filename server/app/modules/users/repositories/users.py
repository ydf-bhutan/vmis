import uuid

from sqlalchemy import SQLColumnExpression, exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.locations.models import Location, LocationType
from app.modules.organizations.models import Organization, OrganizationMembership
from app.modules.roles.models import Role, RolePermission, UserRole
from app.modules.users.models import User, UserProfile, UserStatus
from app.shared import PaginationMeta, PaginationParams, paginate_statement
from app.shared.responses import paginate_mappings


def undeleted_user_exists(
    user_id: SQLColumnExpression[uuid.UUID | None] | uuid.UUID | None,
):
    return (
        select(User.id)
        .where(User.id == user_id, User.deleted_at.is_(None))
        .correlate_except(User)
        .exists()
    )


async def username_taken(
    session: AsyncSession, username: str, *, exclude_user_id: uuid.UUID
) -> bool:
    # Matches the expression and predicate of uq_users_username_lower.
    return bool(
        await session.scalar(
            select(
                exists().where(
                    User.deleted_at.is_(None),
                    func.lower(User.username) == username.lower(),
                    User.id != exclude_user_id,
                )
            )
        )
    )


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
        .execution_options(populate_existing=True)
    )


async def get_user_by_id(session: AsyncSession, user_id: uuid.UUID) -> User | None:
    return await session.get(User, user_id)


def display_name():
    """SQL name shown in directories; requires a UserProfile outer join."""
    return func.coalesce(
        func.nullif(
            func.trim(
                func.concat_ws(" ", UserProfile.first_name, UserProfile.last_name)
            ),
            "",
        ),
        func.nullif(func.trim(UserProfile.full_name), ""),
        User.username,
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


def _managed_user_search(search: str):
    pattern = (
        "%"
        + search.strip()
        .lower()
        .replace("\\", "\\\\")
        .replace("%", "\\%")
        .replace("_", "\\_")
        + "%"
    )
    return or_(
        func.lower(User.email).like(pattern, escape="\\"),
        func.lower(UserProfile.full_name).like(pattern, escape="\\"),
        func.lower(
            func.concat_ws(
                " ",
                UserProfile.first_name,
                UserProfile.last_name,
            )
        ).like(pattern, escape="\\"),
        func.lower(User.username).like(pattern, escape="\\"),
    )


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
        statement = statement.outerjoin(UserProfile, UserProfile.user_id == User.id)
    if search:
        statement = statement.where(_managed_user_search(search))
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
        statement = statement.where(UserProfile.location_id.in_(select(roots.c.id)))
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
        statement = statement.where(current_membership)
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


async def list_user_options(
    session: AsyncSession,
    pagination: PaginationParams,
    *,
    search: str | None,
    status: UserStatus | None,
    scoped_location_ids: list[uuid.UUID] | None,
    include_avatar: bool,
):
    name = func.coalesce(func.nullif(UserProfile.full_name, ""), User.username)
    statement = (
        select(User.id, name.label("name"))
        .outerjoin(UserProfile, UserProfile.user_id == User.id)
        .where(User.deleted_at.is_(None))
        .order_by(User.created_at.desc(), User.id)
    )
    if include_avatar:
        statement = statement.add_columns(
            UserProfile.profile_image_file_id.label("avatar_file_id")
        )
    if scoped_location_ids is not None:
        statement = statement.where(UserProfile.location_id.in_(scoped_location_ids))
    if search:
        statement = statement.where(_managed_user_search(search))
    if status is not None:
        statement = statement.where(User.status == status)
    return await paginate_mappings(session, statement, pagination)
