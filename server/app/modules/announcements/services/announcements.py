import uuid
from datetime import UTC
from typing import Any

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.announcements.models import Announcement, AnnouncementAttachment
from app.modules.announcements.schemas.announcement import (
    MAX_ATTACHMENTS,
    AnnouncementCreate,
    AnnouncementUpdate,
)
from app.modules.announcements.services.announcement_audience import replace_audience
from app.modules.announcements.services.announcement_rules import (
    audit,
    clean_content,
    now,
    pin_fields,
    retrieve,
    schedule_time,
    validate_description,
    validate_draft,
    validate_publish,
    validate_publish_title,
    write,
)
from app.modules.files.constants import FileStatus
from app.modules.files.models import File
from app.modules.files.policies.access import FileActor
from app.modules.files.services.files import FileService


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
