import uuid

from sqlalchemy import distinct, exists, func, literal, or_, select
from sqlalchemy.orm import selectinload

from app.modules.coordinators.models import (
    AdministrativeAreaCoordinatorAssignment as ACA,
)
from app.modules.coordinators.models import OrganizationCoordinatorAssignment as OCA
from app.modules.coordinators.services.scope import live_assignment, role_exists
from app.modules.files.constants import FileStatus
from app.modules.files.models import File
from app.modules.locations.models import Country, Location, LocationType
from app.modules.organizations.models import Organization
from app.modules.permissions.catalog import permission_groups_for
from app.modules.permissions.models import Permission
from app.modules.roles.models import Role, RolePermission, UserRole
from app.modules.users.models import User, UserProfile, UserStatus
from app.shared.responses import paginate_statement

from .models import PublicCoordinatorProfile as Profile
from .models import PublicCoordinatorRevision as Revision
from .schemas import AssignmentRead


def organization_assignments(user_id=None):
    query = (
        select(OCA, Organization)
        .join(Organization, Organization.id == OCA.organization_id)
        .where(
            live_assignment(OCA),
            Organization.status == "ACTIVE",
            role_exists(OCA.user_id, "CLUSTER_COORDINATOR"),
        )
    )

    return query if user_id is None else query.where(OCA.user_id == user_id)


def area_assignments(user_id=None):
    query = (
        select(ACA, Location)
        .join(Location, Location.id == ACA.administrative_area_id)
        .join(
            LocationType,
            LocationType.id == Location.location_type_id,
        )
        .join(Country, Country.id == Location.country_id)
        .where(
            live_assignment(ACA),
            Location.is_active.is_(True),
            LocationType.is_active.is_(True),
            LocationType.code == "DZONGKHAG",
            Country.is_active.is_(True),
            Country.is_bhutan.is_(True),
            role_exists(ACA.user_id, "DZONGKHAG_COORDINATOR"),
        )
    )

    return query if user_id is None else query.where(ACA.user_id == user_id)


def eligible():
    return (
        User.deleted_at.is_(None)
        & (User.status == UserStatus.ACTIVE)
        & or_(
            exists(organization_assignments(User.id).correlate(User)),
            exists(area_assignments(User.id).correlate(User)),
        )
    )


def published():
    return Profile.is_published.is_(True) & exists(
        select(Revision.id)
        .join(
            File,
            File.id == Revision.portrait_file_id,
        )
        .where(
            Revision.id == Profile.published_revision_id,
            Revision.user_id == User.id,
            Revision.status == "APPROVED",
            File.status == FileStatus.READY,
            File.deleted_at.is_(None),
            File.is_temporary.is_(False),
            File.purpose == "COORDINATOR_PUBLIC_PORTRAIT",
        )
        .correlate(Profile, User)
    )


def display_name():
    parts = [
        func.nullif(func.trim(column), "")
        for column in (
            UserProfile.first_name,
            UserProfile.last_name,
        )
    ]
    return func.coalesce(
        func.nullif(func.concat_ws(" ", *parts), ""),
        func.nullif(func.trim(UserProfile.full_name), ""),
    )


def publicly_listed():
    return published() & exists(
        select(UserProfile.user_id)
        .where(UserProfile.user_id == User.id, display_name().is_not(None))
        .correlate(User)
    )


async def profile_states(db, user_ids):
    if not user_ids:
        return {}
    rows = await db.execute(
        select(
            User.id,
            func.coalesce(Profile.version, 0),
            func.coalesce(publicly_listed(), False),
            func.coalesce(Revision.status, "DRAFT"),
        )
        .outerjoin(Profile, Profile.user_id == User.id)
        .outerjoin(Revision, Revision.id == Profile.draft_revision_id)
        .where(User.id.in_(user_ids))
    )
    return {
        user_id: (version, visible, status)
        for user_id, version, visible, status in rows
    }


def user_query():
    return select(User).where(eligible()).options(selectinload(User.profile))


async def get_user(db, user_id, *, lock=False):
    stmt = user_query().where(User.id == user_id)
    if lock:
        stmt = stmt.with_for_update(of=User)
    return await db.scalar(stmt)


async def assignments_for_users(db, user_ids) -> dict:
    result: dict[uuid.UUID, list[AssignmentRead]] = {
        user_id: [] for user_id in user_ids
    }
    if not result:
        return result
    areas = await db.execute(
        area_assignments()
        .where(ACA.user_id.in_(user_ids))
        .order_by(Location.name, ACA.id)
    )
    for assignment, location in areas:
        result[assignment.user_id].append(
            AssignmentRead(
                kind="ADMINISTRATIVE_AREA",
                role="Dzongkhag Coordinator",
                dzongkhag=location.name,
            )
        )
    orgs = (
        await db.execute(
            organization_assignments()
            .where(OCA.user_id.in_(user_ids))
            .order_by(Organization.name, OCA.id)
        )
    ).all()
    locations = {org.location_id for _, org in orgs if org.location_id}
    dzongkhags = await dzongkhags_for_locations(db, locations) if locations else {}
    for assignment, org in orgs:
        result[assignment.user_id].append(
            AssignmentRead(
                kind="ORGANIZATION",
                role="Cluster Coordinator",
                organization=org.name,
                dzongkhag=dzongkhags.get(org.location_id),
            )
        )
    return result


async def dzongkhags_for_locations(db, locations) -> dict:
    tree = (
        select(
            Location.id.label("origin"),
            Location.id,
            Location.parent_id,
            literal(0).label("depth"),
        )
        .where(Location.id.in_(locations))
        .cte(recursive=True)
    )
    tree = tree.union_all(
        select(tree.c.origin, Location.id, Location.parent_id, tree.c.depth + 1)
        .join(tree, Location.id == tree.c.parent_id)
        .where(tree.c.depth < 63)
    )
    rows = await db.execute(
        select(tree.c.origin, Location.name)
        .join(Location, Location.id == tree.c.id)
        .join(LocationType, LocationType.id == Location.location_type_id)
        .join(Country, Country.id == Location.country_id)
        .where(
            LocationType.code == "DZONGKHAG",
            Location.is_active.is_(True),
            LocationType.is_active.is_(True),
            Country.is_bhutan.is_(True),
            Country.is_active.is_(True),
        )
        .distinct(tree.c.origin)
        .order_by(tree.c.origin, tree.c.depth)
    )
    return {origin: name for origin, name in rows}


async def assignments(db, user_id) -> list[AssignmentRead]:
    return (await assignments_for_users(db, [user_id]))[user_id]


async def reviewer_ids(db, permission: str) -> list[uuid.UUID]:
    """Active accounts that can review profiles, for submission notifications."""
    current = func.now()
    return list(
        await db.scalars(
            select(distinct(User.id))
            .join(UserRole, UserRole.user_id == User.id)
            .join(Role, Role.id == UserRole.role_id)
            .join(RolePermission, RolePermission.role_id == Role.id)
            .join(Permission, Permission.id == RolePermission.permission_id)
            .where(
                User.status == UserStatus.ACTIVE,
                User.deleted_at.is_(None),
                Role.is_active.is_(True),
                Permission.is_active.is_(True),
                Permission.code.in_(permission_groups_for(permission)),
                UserRole.expires_at.is_(None) | (UserRole.expires_at > current),
            )
            .order_by(User.id)
            .limit(500)
        )
    )


async def list_users(
    db,
    pagination,
    *,
    public=False,
    search=None,
    visibility=None,
    review_status=None,
    kind=None,
    dzongkhag=None,
    organization=None,
):
    stmt = (
        user_query()
        .outerjoin(Profile, Profile.user_id == User.id)
        .outerjoin(Revision, Revision.id == Profile.draft_revision_id)
    )
    if public:
        stmt = stmt.where(publicly_listed())
    if visibility == "PUBLISHED":
        stmt = stmt.where(publicly_listed())
    elif visibility == "NOT_PUBLISHED":
        stmt = stmt.where(~func.coalesce(publicly_listed(), False))
    if review_status:
        stmt = stmt.where(func.coalesce(Revision.status, "DRAFT") == review_status)
    if kind == "ORGANIZATION":
        stmt = stmt.where(exists(organization_assignments(User.id).correlate(User)))
    elif kind == "ADMINISTRATIVE_AREA":
        stmt = stmt.where(exists(area_assignments(User.id).correlate(User)))
    if organization:
        stmt = stmt.where(
            exists(
                organization_assignments(User.id)
                .where(Organization.name == organization)
                .correlate(User)
            )
        )
    if dzongkhag:
        nodes = (
            select(Location.id, literal(0).label("depth"))
            .join(LocationType, LocationType.id == Location.location_type_id)
            .where(
                Location.name == dzongkhag,
                LocationType.code == "DZONGKHAG",
                Location.is_active.is_(True),
            )
            .cte("directory_locations", recursive=True)
        )
        nodes = nodes.union_all(
            select(Location.id, nodes.c.depth + 1)
            .join(nodes, Location.parent_id == nodes.c.id)
            .where(Location.is_active.is_(True), nodes.c.depth < 63)
        )
        stmt = stmt.where(
            or_(
                exists(
                    area_assignments(User.id)
                    .where(Location.name == dzongkhag)
                    .correlate(User)
                ),
                exists(
                    organization_assignments(User.id)
                    .where(Organization.location_id.in_(select(nodes.c.id)))
                    .correlate(User)
                ),
            )
        )
    if search and search.strip():
        term = search.strip()
        names = exists(
            select(UserProfile.user_id).where(
                UserProfile.user_id == User.id,
                display_name().icontains(term, autoescape=True),
            )
        )
        orgs = exists(
            organization_assignments(User.id)
            .where(Organization.name.icontains(term, autoescape=True))
            .correlate(User)
        )
        matches = names | orgs
        if not public:
            matches |= User.username.icontains(term, autoescape=True)
        stmt = stmt.where(matches)
    if public:
        public_name = (
            select(display_name())
            .where(UserProfile.user_id == User.id)
            .correlate(User)
            .scalar_subquery()
        )
        stmt = stmt.order_by(func.lower(public_name), Profile.public_id)
    else:
        stmt = stmt.order_by(User.username, User.id)
    return await paginate_statement(db, stmt, pagination)
