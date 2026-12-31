import uuid
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import Any

from fastapi import HTTPException
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.announcements.services.sanitizer import sanitize_html
from app.modules.audit.services.capture import capture
from app.modules.files.models import File
from app.modules.files.policies.access import FileActor
from app.modules.files.services.files import FileService
from app.modules.resource_categories.models import ResourceCategory
from app.modules.resources.models import Resource, ResourceAttachment, ResourceRole
from app.modules.resources.repositories import resources as repo
from app.modules.resources.schemas.resource import (
    PublicResourceAttachment,
    PublicResourceDownload,
    PublicResourceRead,
    PublicResourceSummary,
    ReferenceRead,
    ResourceAttachmentRead,
    ResourceCreate,
    ResourceRead,
    ResourceStatus,
    ResourceSummary,
    ResourceUpdate,
)
from app.modules.roles.models import Role
from app.modules.roles.repositories.roles import audience_role_available
from app.shared.youtube import extract_youtube_video_id


@asynccontextmanager
async def write(db: AsyncSession):
    try:
        yield
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            409, "Resource data conflicts with an existing record"
        ) from exc
    except BaseException:
        await db.rollback()
        raise


async def audit(
    db: AsyncSession,
    actor: FileActor,
    row: Resource,
    action: str,
    changes: dict[str, Any],
) -> None:
    """Stage one event. Descriptions, links and attachment names stay out."""
    await capture(
        db,
        actor_user_id=actor.user_id,
        action=action,
        entity_type="resource",
        entity_id=row.id,
        changes=changes,
    )


async def role_codes(db: AsyncSession, role_ids: set[uuid.UUID]) -> list[str]:
    if not role_ids:
        return []
    return sorted(await db.scalars(select(Role.code).where(Role.id.in_(role_ids))))


async def retrieve(db: AsyncSession, identifier: uuid.UUID, *, lock: bool = False):
    row = await repo.get(db, identifier, lock=lock)
    if row is None:
        raise HTTPException(404, "Resource not found")
    return row


async def validate_category(
    db: AsyncSession, category_id: uuid.UUID
) -> ResourceCategory:
    category = await db.scalar(
        select(ResourceCategory).where(
            ResourceCategory.id == category_id, ResourceCategory.is_active.is_(True)
        )
    )
    if category is None:
        raise HTTPException(422, "Resource category is invalid or inactive")
    return category


async def validate_roles(db: AsyncSession, access_all: bool, role_ids: list[uuid.UUID]):
    if access_all:
        if role_ids:
            raise HTTPException(
                422, "Everyone cannot be combined with individual roles"
            )
        return
    roles = list(
        (
            await db.scalars(
                select(Role).where(
                    Role.id.in_(role_ids),
                    audience_role_available(),
                )
            )
        ).all()
    )
    if {role.id for role in roles} != set(role_ids):
        raise HTTPException(422, "One or more selected access roles are invalid")
    codes = {role.code for role in roles}
    if "ADMIN" in codes and len(codes) > 1:
        raise HTTPException(422, "Admin Only cannot be combined with other roles")


async def replace_roles(db: AsyncSession, row: Resource, data) -> None:
    await validate_roles(db, data.access_all, data.role_ids)
    row.access_all = data.access_all
    await db.execute(delete(ResourceRole).where(ResourceRole.resource_id == row.id))
    if not data.access_all:
        db.add_all(
            [
                ResourceRole(resource_id=row.id, role_id=role_id)
                for role_id in data.role_ids
            ]
        )


async def attach(
    service: FileService, actor: FileActor, row: Resource, file_id: uuid.UUID
):
    if row.youtube_video_id or row.learning_platform_url:
        raise HTTPException(422, "This resource cannot also contain documents")
    file = await service.promote_file(
        actor, file_id, allowed_purposes={"RESOURCE_ATTACHMENT"}
    )
    policy = service.policies.get("RESOURCE_ATTACHMENT")
    mime_type = file.detected_mime_type or file.mime_type
    if mime_type not in policy.allowed_mime_types:
        raise HTTPException(422, "Resource attachments must be supported documents")
    attachment = ResourceAttachment(
        resource_id=row.id,
        file_id=file.id,
        file_name=file.original_filename,
        file_size=file.size_bytes or 0,
        mime_type=mime_type,
    )
    service.db.add(attachment)
    await service.db.flush()
    return attachment


async def create(service: FileService, actor: FileActor, data: ResourceCreate):
    actor.require("resources.create")
    async with write(service.db):
        category = await validate_category(service.db, data.resource_category_id)
        row = Resource(
            name=data.name,
            youtube_video_id=extract_youtube_video_id(data.youtube_url),
            learning_platform_url=data.learning_platform_url,
            resource_category_id=data.resource_category_id,
            resource_date=data.resource_date,
            description=sanitize_html(data.description),
            status=data.action,
            access_all=data.access_all,
            is_public=data.is_public,
            created_by_user_id=actor.user_id,
            updated_by_user_id=actor.user_id,
        )
        service.db.add(row)
        await service.db.flush()
        await replace_roles(service.db, row, data)
        for file_id in data.attachment_file_ids:
            await attach(service, actor, row, file_id)
        await service.db.flush()
        await audit(
            service.db,
            actor,
            row,
            "resource_created",
            {
                "status": row.status,
                "category": category.name,
                "is_public": row.is_public,
                "access_all": row.access_all,
                "roles": await role_codes(service.db, set(data.role_ids)),
            },
        )
        identifier = row.id
    return await retrieve(service.db, identifier)


async def update(
    service: FileService, actor: FileActor, identifier: uuid.UUID, data: ResourceUpdate
):
    actor.require("resources.update")
    async with write(service.db):
        row = await retrieve(service.db, identifier, lock=True)
        if row.status == "ARCHIVED":
            raise HTTPException(409, "Restore the resource before editing it")
        video_id = (
            extract_youtube_video_id(data.youtube_url)
            if "youtube_url" in data.model_fields_set
            else row.youtube_video_id
        )
        platform_url = (
            data.learning_platform_url
            if "learning_platform_url" in data.model_fields_set
            else row.learning_platform_url
        )
        if (video_id and platform_url) or (
            (video_id or platform_url) and (row.attachments or data.attachment_file_ids)
        ):
            raise HTTPException(422, "Choose one material format for each resource")
        category = await validate_category(service.db, data.resource_category_id)
        is_public = (
            data.is_public if "is_public" in data.model_fields_set else row.is_public
        )
        if is_public and not data.access_all:
            raise HTTPException(
                422, "Make the resource private before restricting its audience"
            )
        description = sanitize_html(data.description)
        previous_category_id = row.resource_category_id
        previous_roles = {item.role_id for item in row.roles}
        next_roles = set() if data.access_all else set(data.role_ids)
        # Values that explain who can find and open the resource, before the edit.
        before: dict[str, Any] = {
            "name": row.name,
            "status": row.status,
            "is_public": row.is_public,
            "access_all": row.access_all,
        }
        changed = {
            label
            for label, differs in {
                "resource_date": row.resource_date != data.resource_date,
                "description": row.description != description,
                "material": (row.youtube_video_id, row.learning_platform_url)
                != (video_id, platform_url),
                "attachments": bool(data.attachment_file_ids),
            }.items()
            if differs
        }
        row.is_public = is_public
        row.name = data.name
        row.resource_category_id = data.resource_category_id
        row.resource_date = data.resource_date
        row.description = description
        if "youtube_url" in data.model_fields_set:
            row.youtube_video_id = extract_youtube_video_id(data.youtube_url)
        if "learning_platform_url" in data.model_fields_set:
            row.learning_platform_url = data.learning_platform_url
        if data.status is not None:
            row.status = data.status
        row.updated_by_user_id = actor.user_id
        await replace_roles(service.db, row, data)
        for file_id in data.attachment_file_ids:
            await attach(service, actor, row, file_id)
        await service.db.flush()
        after: dict[str, Any] = {key: getattr(row, key) for key in before}
        if previous_category_id != row.resource_category_id:
            previous_category = await service.db.get(
                ResourceCategory, previous_category_id
            )
            before["category"] = previous_category.name if previous_category else None
            after["category"] = category.name
        if previous_roles != next_roles:
            before["roles"] = await role_codes(service.db, previous_roles)
            after["roles"] = await role_codes(service.db, next_roles)
        differing = {key for key in after if before[key] != after[key]}
        changed |= differing
        if changed:
            changes: dict[str, Any] = {"changed_fields": sorted(changed)}
            if differing:
                changes["before"] = {key: before[key] for key in sorted(differing)}
                changes["after"] = {key: after[key] for key in sorted(differing)}
            await audit(service.db, actor, row, "resource_updated", changes)
    return await retrieve(service.db, identifier)


async def archive(service: FileService, actor: FileActor, identifier: uuid.UUID):
    actor.require("resources.archive")
    async with write(service.db):
        row = await retrieve(service.db, identifier, lock=True)
        if row.status == "ARCHIVED":
            raise HTTPException(409, "Resource is already archived")
        row.archived_from_status = row.status
        row.status = "ARCHIVED"
        row.archived_at = datetime.now(UTC)
        row.updated_by_user_id = actor.user_id
        await audit(
            service.db,
            actor,
            row,
            "resource_archived",
            {"from": row.archived_from_status, "to": row.status},
        )
    return await retrieve(service.db, identifier)


async def remove(service: FileService, actor: FileActor, identifier: uuid.UUID) -> None:
    actor.require("resources.delete")
    async with write(service.db):
        row = await retrieve(service.db, identifier, lock=True)
        row.deleted_at = datetime.now(UTC)
        row.deleted_by_user_id = actor.user_id
        row.updated_by_user_id = actor.user_id
        await audit(service.db, actor, row, "resource_deleted", {"status": row.status})


async def restore(service: FileService, actor: FileActor, identifier: uuid.UUID):
    actor.require("resources.archive")
    async with write(service.db):
        row = await retrieve(service.db, identifier, lock=True)
        if row.status != "ARCHIVED" or row.archived_from_status not in {
            "DRAFT",
            "ACTIVE",
        }:
            raise HTTPException(409, "Only archived resources can be restored")
        previous = row.status
        row.status = row.archived_from_status
        row.archived_from_status = None
        row.archived_at = None
        row.updated_by_user_id = actor.user_id
        await audit(
            service.db,
            actor,
            row,
            "resource_restored",
            {"from": previous, "to": row.status},
        )
    return await retrieve(service.db, identifier)


async def references(db: AsyncSession, row: Resource):
    category = await db.get(ResourceCategory, row.resource_category_id)
    if category is None:
        raise HTTPException(409, "Resource category is unavailable")
    role_ids = [item.role_id for item in row.roles]
    roles = (
        list((await db.scalars(select(Role).where(Role.id.in_(role_ids)))).all())
        if role_ids
        else []
    )
    labels = {"CLUSTER_COORDINATOR": "School Coordinator"}
    category_ref = ReferenceRead(id=category.id, name=category.name)
    role_refs = [
        ReferenceRead(id=role.id, code=role.code, name=labels.get(role.code, role.name))
        for role in sorted(roles, key=lambda item: item.name)
    ]
    return category_ref, role_refs


def access_label(row: Resource, roles: list[ReferenceRead]) -> str:
    if row.is_public:
        return "Public"
    if row.access_all:
        return "Everyone"
    if len(roles) == 1 and roles[0].code == "ADMIN":
        return "Admin Only"
    return ", ".join(role.name for role in roles)


async def read(db: AsyncSession, row: Resource) -> ResourceRead:
    category, roles = await references(db, row)
    return ResourceRead(
        id=row.id,
        name=row.name,
        category=category,
        resource_date=row.resource_date,
        description=row.description,
        youtube_video_id=row.youtube_video_id,
        learning_platform_url=row.learning_platform_url,
        status=ResourceStatus(row.status),
        access_all=row.access_all,
        is_public=row.is_public,
        access_label=access_label(row, roles),
        roles=roles,
        attachments=[
            ResourceAttachmentRead.model_validate(item, from_attributes=True)
            for item in row.attachments
        ],
        archived_at=row.archived_at,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


async def summary(db: AsyncSession, row: Resource) -> ResourceSummary:
    category, roles = await references(db, row)
    return ResourceSummary(
        id=row.id,
        name=row.name,
        category=category,
        resource_date=row.resource_date,
        status=ResourceStatus(row.status),
        is_public=row.is_public,
        access_label=access_label(row, roles),
        attachment_count=len(row.attachments),
        youtube_video_id=row.youtube_video_id,
        learning_platform_url=row.learning_platform_url,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def public_summary(row: Resource) -> PublicResourceSummary:
    return PublicResourceSummary(
        id=row.id,
        name=row.name,
        category=ReferenceRead(id=row.category.id, name=row.category.name),
        resource_date=row.resource_date,
        attachment_count=row.public_attachment_count
        if row.public_attachment_count is not None
        else len(row.attachments),
        youtube_video_id=row.youtube_video_id,
        learning_platform_url=row.learning_platform_url,
    )


async def public_read(db: AsyncSession, identifier: uuid.UUID) -> PublicResourceRead:
    row = await repo.get_public(db, identifier)
    if row is None:
        raise HTTPException(404, "Resource not found")
    return PublicResourceRead(
        **public_summary(row).model_dump(),
        description=row.description,
        attachments=[
            PublicResourceAttachment.model_validate(item, from_attributes=True)
            for item in sorted(
                row.attachments, key=lambda item: (item.created_at, item.id)
            )
        ],
    )


async def public_download(
    files: FileService,
    resource_id: uuid.UUID,
    attachment_id: uuid.UUID,
    *,
    preview: bool = False,
) -> PublicResourceDownload:
    # Serialize publication changes with authorization and URL issuance.
    async with write(files.db):
        row = await repo.get_public(files.db, resource_id, lock=True)
        attachment = (
            next((item for item in row.attachments if item.id == attachment_id), None)
            if row
            else None
        )
        if attachment is None or (
            preview and attachment.mime_type != "application/pdf"
        ):
            raise HTTPException(404, "Attachment not found")

        async def authorize(file: File) -> bool:
            return (
                file.id == attachment.file_id
                and file.purpose == "RESOURCE_ATTACHMENT"
                and not file.is_temporary
                and (not preview or file.detected_mime_type == "application/pdf")
            )

        download = await files.create_domain_download_url(
            attachment.file_id, actor=None, authorize=authorize, preview=preview
        )
    return PublicResourceDownload(
        download_url=download.download_url, expires_at=download.expires_at
    )
