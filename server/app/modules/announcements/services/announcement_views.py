"""How an announcement is shown."""

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.announcements.models import Announcement
from app.modules.announcements.repositories import announcements as repo
from app.modules.announcements.schemas.announcement import (
    AnnouncementRead,
    AnnouncementStatus,
    AnnouncementSummary,
    AttachmentRead,
    AudienceReference,
    PublishMethod,
)
from app.modules.announcements.services.announcement_rules import pin_active
from app.modules.announcements.services.sanitizer import visible_text
from app.modules.locations.models import Location
from app.modules.organizations.models import Organization
from app.modules.roles.models import Role


async def references(db: AsyncSession, row: Announcement):
    role_ids = [item.role_id for item in row.roles]
    location_ids = [item.location_id for item in row.locations]
    organization_ids = [item.organization_id for item in row.organizations]
    roles = (
        list((await db.scalars(select(Role).where(Role.id.in_(role_ids)))).all())
        if role_ids
        else []
    )
    locations = (
        list(
            (
                await db.scalars(select(Location).where(Location.id.in_(location_ids)))
            ).all()
        )
        if location_ids
        else []
    )
    organizations = (
        list(
            (
                await db.scalars(
                    select(Organization).where(Organization.id.in_(organization_ids))
                )
            ).all()
        )
        if organization_ids
        else []
    )
    return (
        [
            AudienceReference(id=item.id, code=item.code, name=item.name)
            for item in roles
        ],
        [AudienceReference(id=item.id, name=item.name) for item in locations],
        [AudienceReference(id=item.id, name=item.name) for item in organizations],
    )


def audience_label(row: Announcement, refs) -> str:
    if row.target_all:
        return "All Users"
    roles, locations, organizations = refs
    groups = [
        ", ".join(item.name for item in roles),
        ", ".join(item.name for item in locations),
        ", ".join(item.name for item in organizations),
    ]
    return " · ".join(group for group in groups if group) or "Targeted Users"


async def read(
    db: AsyncSession,
    row: Announcement,
    *,
    include_management: bool = True,
    is_unread: bool = False,
    read_at: datetime | None = None,
) -> AnnouncementRead:
    refs = await references(db, row) if include_management else ([], [], [])
    return AnnouncementRead(
        id=row.id,
        title=row.title,
        content=row.content,
        status=AnnouncementStatus(row.status),
        publish_method=PublishMethod(row.publish_method)
        if row.publish_method
        else None,
        target_all=row.target_all if include_management else None,
        audience_label=(audience_label(row, refs) if include_management else None),
        roles=refs[0],
        locations=refs[1],
        organizations=refs[2],
        attachments=[
            AttachmentRead.model_validate(item, from_attributes=True)
            for item in row.attachments
        ],
        scheduled_at=row.scheduled_at,
        published_at=row.published_at,
        archived_at=row.archived_at,
        created_at=row.created_at,
        updated_at=row.updated_at,
        edited_at=row.edited_at,
        is_pinned=pin_active(row),
        pinned_until=row.pinned_until if row.is_pinned else None,
        is_unread=is_unread,
        read_at=read_at,
        read_count=(
            await repo.read_count(db, row.id)
            if include_management and row.published_at
            else None
        ),
    )


async def summary(
    db: AsyncSession,
    row: Announcement,
    *,
    include_management: bool,
    is_unread: bool = False,
) -> AnnouncementSummary:
    audience = await references(db, row) if include_management else None
    excerpt = " ".join(visible_text(row.content).split())
    if len(excerpt) > 240:
        excerpt = excerpt[:237].rstrip() + "..."
    return AnnouncementSummary(
        id=row.id,
        title=row.title,
        status=AnnouncementStatus(row.status),
        audience_label=(
            audience_label(row, audience) if audience is not None else None
        ),
        publish_at=row.published_at or row.scheduled_at,
        created_at=row.created_at,
        updated_at=row.updated_at,
        edited_at=row.edited_at,
        excerpt=excerpt,
        attachment_count=len(row.attachments),
        is_pinned=pin_active(row),
        is_unread=is_unread,
    )


def counts_as_unread(
    row: Announcement, read_at: datetime | None, since: datetime
) -> bool:
    """``since`` comes from ``repo.unread_since`` for the reader."""
    return (
        read_at is None
        and row.status == "PUBLISHED"
        and row.published_at is not None
        and row.published_at >= since
    )
