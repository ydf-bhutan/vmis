import uuid
from datetime import UTC, datetime, timedelta
from typing import Literal

from sqlalchemy import and_, asc, desc, exists, false, func, literal, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.announcements.models import (
    Announcement,
    AnnouncementLocation,
    AnnouncementOrganization,
    AnnouncementReceipt,
    AnnouncementRole,
)
from app.modules.locations.models import Location, LocationType
from app.modules.organizations.models import Organization
from app.modules.roles.models import Role
from app.modules.roles.repositories.roles import audience_role_available
from app.modules.users.models import User, UserProfile
from app.modules.users.repositories.users import display_name
from app.shared import PaginationMeta, PaginationParams, paginate_statement
from app.shared.responses import paginate_mappings


async def audience_choices(
    db: AsyncSession,
) -> tuple[list[Role], list[Location], list[Organization]]:
    roles = list(
        (
            await db.scalars(
                select(Role)
                .where(audience_role_available())
                .order_by(Role.name)
                .limit(100)
            )
        ).all()
    )
    locations = list(
        (
            await db.scalars(
                select(Location)
                .join(LocationType, LocationType.id == Location.location_type_id)
                .where(Location.is_active.is_(True), LocationType.code == "DZONGKHAG")
                .order_by(Location.name)
                .limit(100)
            )
        ).all()
    )
    organizations = list(
        (
            await db.scalars(
                select(Organization)
                .where(Organization.status == "ACTIVE")
                .order_by(Organization.name)
                .limit(500)
            )
        ).all()
    )
    return roles, locations, organizations


# Announcements older than this never count as unread, which bounds every
# reader's unread count. A reader's window also never starts before their
# account existed: newcomers can read older announcements, but only news
# published after they joined is marked new. Pins surface what everyone needs.
UNREAD_WINDOW = timedelta(days=30)

AudienceScope = tuple[set[uuid.UUID], set[uuid.UUID], set[uuid.UUID]]


async def unread_since(db: AsyncSession, user_id: uuid.UUID) -> datetime:
    """The earliest publication time that can still count as unread for this user."""
    window_start = datetime.now(UTC) - UNREAD_WINDOW
    joined = await db.scalar(select(User.created_at).where(User.id == user_id))
    return max(window_start, joined) if joined else window_start


def pin_active(at: datetime):
    return and_(
        Announcement.is_pinned.is_(True),
        or_(Announcement.pinned_until.is_(None), Announcement.pinned_until > at),
    )


def eager(statement):
    return statement.options(
        selectinload(Announcement.roles),
        selectinload(Announcement.locations),
        selectinload(Announcement.organizations),
        selectinload(Announcement.attachments),
    )


async def get(db: AsyncSession, identifier: uuid.UUID, *, lock: bool = False):
    statement = eager(
        select(Announcement).where(
            Announcement.id == identifier, Announcement.deleted_at.is_(None)
        )
    )
    if lock:
        statement = statement.with_for_update()
    # Mutation services use bulk association deletes/inserts. Always repopulate
    # the identity-map instance so response data cannot retain old audiences or
    # attachments after the transaction commits.
    return await db.scalar(statement.execution_options(populate_existing=True))


def audience_condition(
    role_ids: set[uuid.UUID],
    location_ids: set[uuid.UUID],
    organization_ids: set[uuid.UUID],
):
    role_any = exists().where(AnnouncementRole.announcement_id == Announcement.id)
    role_match = (
        exists().where(
            AnnouncementRole.announcement_id == Announcement.id,
            AnnouncementRole.role_id.in_(role_ids),
        )
        if role_ids
        else false()
    )
    location_any = exists().where(
        AnnouncementLocation.announcement_id == Announcement.id
    )
    location_match = (
        exists().where(
            AnnouncementLocation.announcement_id == Announcement.id,
            AnnouncementLocation.location_id.in_(location_ids),
        )
        if location_ids
        else false()
    )
    organization_any = exists().where(
        AnnouncementOrganization.announcement_id == Announcement.id
    )
    organization_match = (
        exists().where(
            AnnouncementOrganization.announcement_id == Announcement.id,
            AnnouncementOrganization.organization_id.in_(organization_ids),
        )
        if organization_ids
        else false()
    )
    return or_(
        Announcement.target_all.is_(True),
        and_(
            Announcement.target_all.is_(False),
            or_(~role_any, role_match),
            or_(~location_any, location_match),
            or_(~organization_any, organization_match),
        ),
    )


async def list_rows(
    db: AsyncSession,
    pagination: PaginationParams,
    *,
    manage: bool,
    role_ids: set[uuid.UUID],
    location_ids: set[uuid.UUID],
    organization_ids: set[uuid.UUID],
    search: str | None,
    status: str | None,
    audience: Literal["ALL", "TARGETED"] | None,
    sort_order: Literal["asc", "desc"],
    unread_for: tuple[uuid.UUID, datetime] | None = None,
) -> tuple[list[Announcement], PaginationMeta]:
    at = datetime.now(UTC)
    statement = eager(select(Announcement).where(Announcement.deleted_at.is_(None)))
    ordering = []
    if manage:
        if status:
            statement = statement.where(Announcement.status == status)
    else:
        statement = statement.where(
            Announcement.status == "PUBLISHED",
            Announcement.published_at <= at,
            audience_condition(role_ids, location_ids, organization_ids),
        )
        if unread_for is not None:
            statement = statement.where(unread(*unread_for))
        # Readers see live pins first; managers keep a plain date order.
        ordering.append(desc(pin_active(at)))
    if search:
        escaped = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        statement = statement.where(
            Announcement.title.ilike(f"%{escaped}%", escape="\\")
        )
    if audience == "ALL":
        statement = statement.where(Announcement.target_all.is_(True))
    elif audience == "TARGETED":
        statement = statement.where(Announcement.target_all.is_(False))
    direction = asc if sort_order == "asc" else desc
    statement = statement.order_by(
        *ordering,
        direction(
            func.coalesce(
                Announcement.published_at,
                Announcement.scheduled_at,
                Announcement.created_at,
            )
        ),
        desc(Announcement.id),
    )
    return await paginate_statement(db, statement, pagination)


def receipt_exists(user_id: uuid.UUID):
    return exists().where(
        AnnouncementReceipt.announcement_id == Announcement.id,
        AnnouncementReceipt.user_id == user_id,
    )


def unread(user_id: uuid.UUID, since: datetime):
    """Published since ``unread_since`` and not yet opened by this reader."""
    return and_(Announcement.published_at >= since, ~receipt_exists(user_id))


def delivered(scope: AudienceScope, at: datetime):
    """Published announcements whose audience includes this reader."""
    return and_(
        Announcement.deleted_at.is_(None),
        Announcement.status == "PUBLISHED",
        Announcement.published_at <= at,
        audience_condition(*scope),
    )


async def receipts(
    db: AsyncSession, user_id: uuid.UUID, announcement_ids: list[uuid.UUID]
) -> dict[uuid.UUID, datetime]:
    if not announcement_ids:
        return {}
    rows = await db.execute(
        select(AnnouncementReceipt.announcement_id, AnnouncementReceipt.read_at).where(
            AnnouncementReceipt.user_id == user_id,
            AnnouncementReceipt.announcement_id.in_(announcement_ids),
        )
    )
    return {announcement_id: read_at for announcement_id, read_at in rows.all()}


async def feed(
    db: AsyncSession,
    user_id: uuid.UUID,
    scope: AudienceScope,
    *,
    since: datetime,
    limit: int,
) -> tuple[int, Announcement | None, list[Announcement], list[Announcement]]:
    """Unread count, the unread one to show first, live pins and other news."""
    at = datetime.now(UTC)
    visible = delivered(scope, at)
    pending = and_(visible, unread(user_id, since))
    pinned = pin_active(at)
    newest = (desc(Announcement.published_at), desc(Announcement.id))
    count = await db.scalar(
        select(func.count()).select_from(Announcement).where(pending)
    )
    latest = await db.scalar(
        eager(
            select(Announcement).where(pending).order_by(desc(pinned), *newest).limit(1)
        )
    )
    pins = (
        await db.scalars(
            eager(
                select(Announcement)
                .where(visible, pinned)
                .order_by(*newest)
                .limit(limit)
            )
        )
    ).all()
    recent = (
        await db.scalars(
            eager(
                select(Announcement)
                .where(visible, ~pinned)
                .order_by(*newest)
                .limit(limit)
            )
        )
    ).all()
    return count or 0, latest, list(pins), list(recent)


async def mark_read(
    db: AsyncSession, announcement_id: uuid.UUID, user_id: uuid.UUID
) -> None:
    await db.execute(
        insert(AnnouncementReceipt)
        .values(announcement_id=announcement_id, user_id=user_id)
        .on_conflict_do_nothing(index_elements=["announcement_id", "user_id"])
    )


async def mark_all_read(
    db: AsyncSession, user_id: uuid.UUID, scope: AudienceScope, *, since: datetime
) -> int:
    pending = select(Announcement.id, literal(user_id)).where(
        delivered(scope, datetime.now(UTC)), unread(user_id, since)
    )
    result = await db.execute(
        insert(AnnouncementReceipt)
        .from_select(["announcement_id", "user_id"], pending)
        .on_conflict_do_nothing(index_elements=["announcement_id", "user_id"])
    )
    return int(getattr(result, "rowcount", 0) or 0)


async def read_count(db: AsyncSession, announcement_id: uuid.UUID) -> int:
    return (
        await db.scalar(
            select(func.count())
            .select_from(AnnouncementReceipt)
            .where(AnnouncementReceipt.announcement_id == announcement_id)
        )
        or 0
    )


async def readers(
    db: AsyncSession, announcement_id: uuid.UUID, pagination: PaginationParams
):
    statement = (
        select(
            AnnouncementReceipt.user_id,
            display_name().label("name"),
            AnnouncementReceipt.read_at,
        )
        .join(User, User.id == AnnouncementReceipt.user_id)
        .outerjoin(UserProfile, UserProfile.user_id == User.id)
        .where(AnnouncementReceipt.announcement_id == announcement_id)
        .order_by(desc(AnnouncementReceipt.read_at), desc(AnnouncementReceipt.user_id))
    )
    return await paginate_mappings(db, statement, pagination)
