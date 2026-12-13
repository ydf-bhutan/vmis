import uuid
from contextlib import asynccontextmanager
from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.announcements.services.sanitizer import sanitize_html
from app.modules.files.models import File
from app.modules.files.policies.access import FileActor
from app.modules.files.services.files import FileService
from app.modules.onboarding.models import AuditLog
from app.modules.resource_categories.models import ResourceCategory
from app.modules.resources import repositories as repo
from app.modules.resources.models import Resource, ResourceAttachment, ResourceRole
from app.modules.resources.schemas import (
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
from app.modules.resources.youtube import extract_youtube_video_id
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
            409, "Resource data conflicts with an existing record"
        ) from exc
    except BaseException:
        await db.rollback()
        raise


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
    if row.youtube_video_id:
        raise HTTPException(422, "A YouTube resource cannot also contain documents")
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
        await validate_category(service.db, data.resource_category_id)
        row = Resource(
            name=data.name,
            youtube_video_id=extract_youtube_video_id(data.youtube_url),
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
        if video_id and (row.attachments or data.attachment_file_ids):
            raise HTTPException(
                422, "A document resource cannot also contain a YouTube video"
            )
        await validate_category(service.db, data.resource_category_id)
        is_public = (
            data.is_public if "is_public" in data.model_fields_set else row.is_public
        )
        if is_public and not data.access_all:
            raise HTTPException(
                422, "Make the resource private before restricting its audience"
            )
        row.is_public = is_public
        row.name = data.name
        row.resource_category_id = data.resource_category_id
        row.resource_date = data.resource_date
        row.description = sanitize_html(data.description)
        if "youtube_url" in data.model_fields_set:
            row.youtube_video_id = extract_youtube_video_id(data.youtube_url)
        if data.status is not None:
            row.status = data.status
        row.updated_by_user_id = actor.user_id
        await replace_roles(service.db, row, data)
        for file_id in data.attachment_file_ids:
            await attach(service, actor, row, file_id)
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
    return await retrieve(service.db, identifier)


async def remove(service: FileService, actor: FileActor, identifier: uuid.UUID) -> None:
    actor.require("resources.delete")
    async with write(service.db):
        row = await retrieve(service.db, identifier, lock=True)
        row.deleted_at = datetime.now(UTC)
        row.deleted_by_user_id = actor.user_id
        row.updated_by_user_id = actor.user_id
        service.db.add(
            AuditLog(
                actor_user_id=actor.user_id,
                action="resource_deleted",
                entity_type="resource",
                entity_id=row.id,
                changes={"status": row.status},
            )
        )


async def restore(service: FileService, actor: FileActor, identifier: uuid.UUID):
    actor.require("resources.archive")
    async with write(service.db):
        row = await retrieve(service.db, identifier, lock=True)
        if row.status != "ARCHIVED" or row.archived_from_status not in {
            "DRAFT",
            "ACTIVE",
        }:
            raise HTTPException(409, "Only archived resources can be restored")
        row.status = row.archived_from_status
        row.archived_from_status = None
        row.archived_at = None
        row.updated_by_user_id = actor.user_id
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
    files: FileService, resource_id: uuid.UUID, attachment_id: uuid.UUID
) -> PublicResourceDownload:
    # Serialize publication changes with authorization and URL issuance.
    async with write(files.db):
        row = await repo.get_public(files.db, resource_id, lock=True)
        attachment = (
            next((item for item in row.attachments if item.id == attachment_id), None)
            if row
            else None
        )
        if attachment is None:
            raise HTTPException(404, "Attachment not found")

        async def authorize(file: File) -> bool:
            return (
                file.id == attachment.file_id
                and file.purpose == "RESOURCE_ATTACHMENT"
                and not file.is_temporary
            )

        download = await files.create_domain_download_url(
            attachment.file_id, actor=None, authorize=authorize
        )
    return PublicResourceDownload(
        download_url=download.download_url, expires_at=download.expires_at
    )


async def public_preview(
    files: FileService, resource_id: uuid.UUID, attachment_id: uuid.UUID
) -> PublicResourceDownload:
    async with write(files.db):
        row = await repo.get_public(files.db, resource_id, lock=True)
        attachment = (
            next((item for item in row.attachments if item.id == attachment_id), None)
            if row
            else None
        )
        if attachment is None or attachment.mime_type != "application/pdf":
            raise HTTPException(404, "PDF preview not found")

        async def authorize(file: File) -> bool:
            return (
                file.id == attachment.file_id
                and file.purpose == "RESOURCE_ATTACHMENT"
                and file.detected_mime_type == "application/pdf"
                and not file.is_temporary
            )

        preview = await files.create_domain_download_url(
            attachment.file_id,
            actor=None,
            authorize=authorize,
            preview=True,
        )
    return PublicResourceDownload(
        download_url=preview.download_url, expires_at=preview.expires_at
    )
