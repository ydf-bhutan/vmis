import uuid
from datetime import UTC, datetime
from typing import Literal

from sqlalchemy import and_, asc, desc, exists, false, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.announcements.models import (
    Announcement,
    AnnouncementLocation,
    AnnouncementOrganization,
    AnnouncementRole,
)
from app.shared import PaginationMeta, PaginationParams, paginate_statement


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
) -> tuple[list[Announcement], PaginationMeta]:
    statement = eager(select(Announcement).where(Announcement.deleted_at.is_(None)))
    if manage:
        if status:
            statement = statement.where(Announcement.status == status)
    else:
        statement = statement.where(
            Announcement.status == "PUBLISHED",
            Announcement.published_at <= datetime.now(UTC),
            audience_condition(role_ids, location_ids, organization_ids),
        )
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
