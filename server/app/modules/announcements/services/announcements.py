import uuid
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import Any

from fastapi import HTTPException
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.announcements import repositories as repo
from app.modules.announcements.models import (
    Announcement,
    AnnouncementAttachment,
    AnnouncementLocation,
    AnnouncementOrganization,
    AnnouncementRole,
)
from app.modules.announcements.schemas import (
    AnnouncementCreate,
    AnnouncementRead,
    AnnouncementStatus,
    AnnouncementSummary,
    AnnouncementUpdate,
    AttachmentRead,
    AudienceReference,
    PublishMethod,
)
from app.modules.announcements.schemas.announcement import MAX_ATTACHMENTS
from app.modules.announcements.services.sanitizer import sanitize_html, visible_text
from app.modules.audit.capture import capture
from app.modules.files.constants import FileStatus
from app.modules.files.models import File
from app.modules.files.policies.access import FileActor
from app.modules.files.services.files import FileService
from app.modules.locations.models import Location, LocationType
from app.modules.organizations.models import Organization
from app.modules.roles.models import Role
from app.modules.roles.repositories.roles import audience_role_available


@asynccontextmanager
async def write(db: AsyncSession):
    try:
        yield
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            409, "Announcement data conflicts with an existing record"
        ) from exc
    except BaseException:
        await db.rollback()
        raise


def now() -> datetime:
    return datetime.now(UTC)


async def audit(
    db: AsyncSession,
    actor_id: uuid.UUID | None,
    row: Announcement,
    action: str,
    changes: dict[str, Any],
) -> None:
    """Stage one event. Content, attachment names and audience members stay out."""
    await capture(
        db,
        actor_user_id=actor_id,
        system_name="Announcement publisher" if actor_id is None else None,
        action=action,
        entity_type="announcement",
        entity_id=row.id,
        changes=changes,
    )


def schedule_time(value: datetime | None) -> str | None:
    return value.astimezone(UTC).isoformat() if value else None


def clean_content(value: str) -> str:
    """Sanitized HTML, or an empty string when nothing would be visible."""
    content = sanitize_html(value)
    return content if visible_text(content).strip() else ""


def validate_description(content: str) -> None:
    if not visible_text(content).strip():
        raise HTTPException(422, "Add a description before publishing")


def validate_draft(title: str, content: str) -> None:
    if not title.strip() and not visible_text(content):
        raise HTTPException(
            422, "Enter a title or content before saving an announcement draft"
        )


def pin_fields(data) -> tuple[bool, datetime | None]:
    """The pin to store: an end time only means something while pinned."""
    if not data.is_pinned:
        return False, None
    until = data.pinned_until.astimezone(UTC) if data.pinned_until else None
    if until is not None and until <= now():
        raise HTTPException(422, "Choose a future time for the pin to end")
    return True, until


def pin_active(row: Announcement, at: datetime | None = None) -> bool:
    at = at or now()
    return row.is_pinned and (row.pinned_until is None or row.pinned_until > at)


def validate_publish_title(title: str) -> None:
    if not 3 <= len(title.strip()) <= 200:
        raise HTTPException(422, "Title must contain 3 to 200 characters")


def validate_publish(
    row: Announcement,
    *,
    schedule: datetime | None = None,
    has_audience: bool | None = None,
) -> None:
    validate_publish_title(row.title)
    validate_description(row.content)
    if has_audience is None:
        has_audience = bool(row.roles or row.locations or row.organizations)
    if not row.target_all and not has_audience:
        raise HTTPException(422, "Select at least one target audience")
    if schedule is not None and schedule.astimezone(UTC) <= now():
        raise HTTPException(422, "Scheduled publication time must be in the future")


async def validate_audience(db: AsyncSession, data) -> None:
    if data.target_all:
        return
    if not (data.role_ids or data.location_ids or data.organization_ids):
        raise HTTPException(422, "Select at least one target audience")
    if data.role_ids:
        found = set(
            (
                await db.scalars(
                    select(Role.id).where(
                        Role.id.in_(data.role_ids),
                        audience_role_available(),
                    )
                )
            ).all()
        )
        if found != set(data.role_ids):
            raise HTTPException(422, "One or more selected role values are invalid")
    if data.location_ids:
        found = set(
            (
                await db.scalars(
                    select(Location.id)
                    .join(LocationType, LocationType.id == Location.location_type_id)
                    .where(
                        Location.id.in_(data.location_ids),
                        Location.is_active.is_(True),
                        LocationType.code == "DZONGKHAG",
                    )
                )
            ).all()
        )
        if found != set(data.location_ids):
            raise HTTPException(
                422, "One or more selected Dzongkhag values are invalid"
            )
    if data.organization_ids:
        found = set(
            (
                await db.scalars(
                    select(Organization.id).where(
                        Organization.id.in_(data.organization_ids),
                        Organization.status == "ACTIVE",
                    )
                )
            ).all()
        )
        if found != set(data.organization_ids):
            raise HTTPException(
                422, "One or more selected organization values are invalid"
            )


async def replace_audience(db: AsyncSession, row: Announcement, data) -> None:
    await validate_audience(db, data)
    row.target_all = data.target_all
    await db.execute(
        delete(AnnouncementRole).where(AnnouncementRole.announcement_id == row.id)
    )
    await db.execute(
        delete(AnnouncementLocation).where(
            AnnouncementLocation.announcement_id == row.id
        )
    )
    await db.execute(
        delete(AnnouncementOrganization).where(
            AnnouncementOrganization.announcement_id == row.id
        )
    )
    if not data.target_all:
        # Do not assign these through unloaded AsyncSession relationships. The
        # assignment first reads the old collection and can trigger implicit IO,
        # which SQLAlchemy correctly rejects with MissingGreenlet (xd2s).
        db.add_all(
            [
                AnnouncementRole(announcement_id=row.id, role_id=value)
                for value in data.role_ids
            ]
            + [
                AnnouncementLocation(announcement_id=row.id, location_id=value)
                for value in data.location_ids
            ]
            + [
                AnnouncementOrganization(announcement_id=row.id, organization_id=value)
                for value in data.organization_ids
            ]
        )


async def attach(
    service: FileService, actor: FileActor, row: Announcement, file_id: uuid.UUID
):
    file = await service.promote_file(
        actor, file_id, allowed_purposes={"ANNOUNCEMENT_ATTACHMENT"}
    )
    attachment = AnnouncementAttachment(
        announcement_id=row.id,
        file_id=file.id,
        file_name=file.original_filename,
        file_size=file.size_bytes or 0,
        mime_type=file.detected_mime_type or file.mime_type,
    )
    service.db.add(attachment)
    await service.db.flush()
    return attachment


async def detach(db: AsyncSession, attachment: AnnouncementAttachment) -> None:
    """Remove an attachment and retire its file, as events do for theirs."""
    file = await db.get(File, attachment.file_id, with_for_update=True)
    if file is not None and file.deleted_at is None:
        file.status = FileStatus.DELETED
        file.deleted_at = now()
    await db.delete(attachment)


async def create(service: FileService, actor: FileActor, data: AnnouncementCreate):
    actor.require("announcements.create")
    db = service.db
    content = clean_content(data.content)
    if data.action == "DRAFT":
        validate_draft(data.title, content)
    else:
        validate_publish_title(data.title)
        validate_description(content)
    is_pinned, pinned_until = pin_fields(data)
    async with write(db):
        row = Announcement(
            title=data.title,
            content=content,
            is_pinned=is_pinned,
            pinned_until=pinned_until,
            created_by_user_id=actor.user_id,
            updated_by_user_id=actor.user_id,
        )
        db.add(row)
        await db.flush()
        await replace_audience(db, row, data)
        await db.flush()
        for file_id in data.attachment_file_ids:
            await attach(service, actor, row, file_id)
        has_audience = bool(data.role_ids or data.location_ids or data.organization_ids)
        if data.action == "PUBLISH_NOW":
            validate_publish(row, has_audience=has_audience)
            row.status, row.publish_method, row.published_at = "PUBLISHED", "NOW", now()
        elif data.action == "SCHEDULE":
            if data.scheduled_at is None:
                raise HTTPException(422, "Scheduled publication time is required")
            validate_publish(row, schedule=data.scheduled_at, has_audience=has_audience)
            row.status, row.publish_method = "SCHEDULED", "SCHEDULED"
            row.scheduled_at = data.scheduled_at.astimezone(UTC)
        await db.flush()
        await audit(
            db,
            actor.user_id,
            row,
            "announcement_created",
            {
                "status": row.status,
                "target_all": data.target_all,
                **(
                    {"scheduled_at": schedule_time(row.scheduled_at)}
                    if data.action == "SCHEDULE"
                    else {}
                ),
            },
        )
        identifier = row.id
    return await retrieve(db, identifier)


async def retrieve(db: AsyncSession, identifier: uuid.UUID, *, lock=False):
    row = await repo.get(db, identifier, lock=lock)
    if row is None:
        raise HTTPException(404, "Announcement not found")
    return row


async def update(
    service: FileService,
    actor: FileActor,
    identifier: uuid.UUID,
    data: AnnouncementUpdate,
):
    actor.require("announcements.update")
    async with write(service.db):
        row = await retrieve(service.db, identifier, lock=True)
        if row.status == "ARCHIVED":
            raise HTTPException(409, "Archived announcements cannot be edited")
        if row.status != "DRAFT":
            actor.require("announcements.publish")
        if (
            data.expected_updated_at is not None
            and data.expected_updated_at != row.updated_at
        ):
            raise HTTPException(
                409, "This announcement has changed. Reload it before editing again."
            )
        content = clean_content(data.content)
        is_pinned, pinned_until = (
            (row.is_pinned, row.pinned_until)
            if (data.is_pinned, data.pinned_until) == (row.is_pinned, row.pinned_until)
            else pin_fields(data)
        )
        current_files = {item.id: item for item in row.attachments}
        removed = set(data.remove_attachment_ids)
        if not removed <= current_files.keys():
            raise HTTPException(
                422, "One or more attachments are not on this announcement"
            )
        if len(current_files) - len(removed) + len(data.attachment_file_ids) > (
            MAX_ATTACHMENTS
        ):
            raise HTTPException(
                422, f"An announcement can have at most {MAX_ATTACHMENTS} attachments"
            )
        changed = []
        if row.title != data.title:
            changed.append("title")
        if row.content != content:
            changed.append("content")
        if removed or data.attachment_file_ids:
            changed.append("attachments")
        if (is_pinned, pinned_until) != (row.is_pinned, row.pinned_until):
            changed.append("pin")
        current_audience = (
            row.target_all,
            {item.role_id for item in row.roles},
            {item.location_id for item in row.locations},
            {item.organization_id for item in row.organizations},
        )
        next_audience = (
            data.target_all,
            set() if data.target_all else set(data.role_ids),
            set() if data.target_all else set(data.location_ids),
            set() if data.target_all else set(data.organization_ids),
        )
        if current_audience != next_audience:
            changed.append("audience")
        if not changed:
            return row
        # Validate before assigning: the next statement autoflushes, and the
        # database refuses a published announcement without a description.
        if row.status == "DRAFT":
            validate_draft(data.title, content)
        else:
            validate_publish_title(data.title)
            validate_description(content)
            if not data.target_all and not (
                data.role_ids or data.location_ids or data.organization_ids
            ):
                raise HTTPException(422, "Select at least one target audience")
        row.title = data.title
        row.content = content
        row.is_pinned, row.pinned_until = is_pinned, pinned_until
        row.updated_by_user_id = actor.user_id
        if "audience" in changed:
            await replace_audience(service.db, row, data)
        for attachment_id in removed:
            await detach(service.db, current_files[attachment_id])
        for file_id in data.attachment_file_ids:
            await attach(service, actor, row, file_id)
        await service.db.flush()
        stamp = now()
        # Pinning changes where an announcement appears, not what it says.
        if row.status == "PUBLISHED" and set(changed) - {"pin"}:
            row.edited_at = stamp
        row.updated_at = stamp
        changes: dict[str, Any] = {"fields": changed}
        if current_audience[0] != data.target_all:
            changes["before"] = {"target_all": current_audience[0]}
            changes["after"] = {"target_all": data.target_all}
        await audit(service.db, actor.user_id, row, "announcement_updated", changes)
    return await retrieve(service.db, identifier)


async def remove(service: FileService, actor: FileActor, identifier: uuid.UUID) -> None:
    actor.require("announcements.delete")
    async with write(service.db):
        row = await retrieve(service.db, identifier, lock=True)
        row.deleted_at = now()
        row.deleted_by_user_id = actor.user_id
        row.updated_by_user_id = actor.user_id
        await audit(
            service.db,
            actor.user_id,
            row,
            "announcement_deleted",
            {"status": row.status},
        )


async def publish(service: FileService, actor: FileActor, identifier: uuid.UUID):
    actor.require("announcements.publish")
    async with write(service.db):
        row = await retrieve(service.db, identifier, lock=True)
        if row.status not in {"DRAFT", "SCHEDULED"}:
            raise HTTPException(
                409, "Only draft or scheduled announcements can be published"
            )
        validate_publish(row)
        previous = row.status
        row.status, row.publish_method, row.published_at = "PUBLISHED", "NOW", now()
        row.scheduled_at = None
        row.updated_by_user_id = actor.user_id
        await audit(
            service.db,
            actor.user_id,
            row,
            "announcement_published",
            {"from": previous, "to": row.status},
        )
    return await retrieve(service.db, identifier)


async def schedule(
    service: FileService, actor: FileActor, identifier: uuid.UUID, when: datetime
):
    actor.require("announcements.publish")
    async with write(service.db):
        row = await retrieve(service.db, identifier, lock=True)
        if row.status not in {"DRAFT", "SCHEDULED"}:
            raise HTTPException(
                409, "Only draft or scheduled announcements can be scheduled"
            )
        validate_publish(row, schedule=when)
        previous, previous_time = row.status, row.scheduled_at
        row.status, row.publish_method = "SCHEDULED", "SCHEDULED"
        row.scheduled_at = when.astimezone(UTC)
        row.updated_by_user_id = actor.user_id
        if (previous, previous_time) != (row.status, row.scheduled_at):
            await audit(
                service.db,
                actor.user_id,
                row,
                "announcement_scheduled",
                {
                    "from": previous,
                    "to": row.status,
                    "before": {"scheduled_at": schedule_time(previous_time)},
                    "after": {"scheduled_at": schedule_time(row.scheduled_at)},
                },
            )
    return await retrieve(service.db, identifier)


async def cancel_schedule(
    service: FileService, actor: FileActor, identifier: uuid.UUID
):
    actor.require("announcements.publish")
    async with write(service.db):
        row = await retrieve(service.db, identifier, lock=True)
        if row.status != "SCHEDULED":
            raise HTTPException(409, "Only scheduled announcements can be cancelled")
        previous, previous_time = row.status, row.scheduled_at
        row.status, row.publish_method, row.scheduled_at = "DRAFT", None, None
        row.updated_by_user_id = actor.user_id
        await audit(
            service.db,
            actor.user_id,
            row,
            "announcement_schedule_cancelled",
            {
                "from": previous,
                "to": row.status,
                "before": {"scheduled_at": schedule_time(previous_time)},
            },
        )
    return await retrieve(service.db, identifier)


async def archive(service: FileService, actor: FileActor, identifier: uuid.UUID):
    actor.require("announcements.archive")
    async with write(service.db):
        row = await retrieve(service.db, identifier, lock=True)
        if row.status != "PUBLISHED":
            raise HTTPException(409, "Only published announcements can be archived")
        previous = row.status
        row.status, row.archived_at = "ARCHIVED", now()
        # Archived announcements leave readers' lists, so they cannot stay pinned.
        row.is_pinned, row.pinned_until = False, None
        row.updated_by_user_id = actor.user_id
        await audit(
            service.db,
            actor.user_id,
            row,
            "announcement_archived",
            {"from": previous, "to": row.status},
        )
    return await retrieve(service.db, identifier)


async def publish_due(db: AsyncSession, *, limit: int = 100) -> int:
    published = 0
    async with write(db):
        rows = list(
            (
                await db.scalars(
                    select(Announcement)
                    .where(
                        Announcement.status == "SCHEDULED",
                        Announcement.deleted_at.is_(None),
                        Announcement.scheduled_at <= now(),
                    )
                    .order_by(Announcement.scheduled_at, Announcement.id)
                    .limit(limit)
                    .with_for_update(skip_locked=True)
                )
            ).all()
        )
        stamp = now()
        for row in rows:
            previous = row.status
            row.status, row.published_at = "PUBLISHED", stamp
            await audit(
                db,
                None,
                row,
                "announcement_published",
                {
                    "from": previous,
                    "to": row.status,
                    "scheduled_at": schedule_time(row.scheduled_at),
                },
            )
            published += 1
    return published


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
