import uuid

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.events.repositories import access as access_repo
from app.modules.events.repositories import events as events_repo
from app.modules.events.repositories import reports as reports_repo
from app.modules.events.services import event_access as event_access_service
from app.modules.events.services import opportunities as opportunities_service
from app.modules.files.models import File
from app.modules.files.policies.access import FileActor
from app.modules.files.schemas.file import DownloadResponse
from app.modules.files.services.files import FileService


async def report_attachment_url(
    session: AsyncSession,
    files: FileService,
    file_actor: FileActor,
    *,
    event_id: uuid.UUID,
    file_id: uuid.UUID,
    user_id: uuid.UUID,
) -> DownloadResponse:
    event = await events_repo.get_event(session, event_id)
    report = await reports_repo.get_event_report(session, event_id)
    if (
        event is None
        or report is None
        or not any(
            link.file_id == file_id and link.file.deleted_at is None
            for link in report.attachments
        )
    ):
        raise HTTPException(404, "Event report attachment not found")
    is_admin, can_review = await event_access_service.event_visibility_context(
        session, user_id
    )
    if not await reports_repo.can_review_report(session, user_id, event_id):
        await event_access_service.require_event_visible(
            session,
            event,
            user_id,
            is_admin=is_admin,
            can_review=can_review,
            read_only=True,
        )

    async def is_event_report_attachment(file: File) -> bool:
        return file.id == file_id and file.deleted_at is None

    return await files.create_domain_download_url(
        file_id, actor=file_actor, authorize=is_event_report_attachment
    )


async def event_attachment_url(
    session: AsyncSession,
    files: FileService,
    file_actor: FileActor,
    *,
    event_id: uuid.UUID,
    file_id: uuid.UUID,
    user_id: uuid.UUID,
) -> DownloadResponse:
    event = await events_repo.get_event(session, event_id)
    is_attachment = event is not None and any(
        link.file_id == file_id and link.file.deleted_at is None
        for link in event.file_links
    )
    is_banner = (
        event is not None
        and event.banner_file_id == file_id
        and event.banner_image_file is not None
        and event.banner_image_file.deleted_at is None
    )
    if event is None or not (is_attachment or is_banner):
        raise HTTPException(404, "Event attachment not found")
    from app.modules.permissions.repositories import get_user_permission_codes

    permissions = await get_user_permission_codes(session, user_id)
    is_admin, can_review = await event_access_service.event_visibility_context(
        session, user_id
    )
    can_manage = "events.read" in permissions and (
        (is_admin and event.status != "DRAFT")
        or event.created_by_user_id == user_id
        or bool(await access_repo.co_managed_event_ids(session, user_id, [event.id]))
        or (can_review and event.status == "PENDING_APPROVAL")
    )
    if not can_manage:
        if "activities.read" not in permissions:
            raise HTTPException(404, "Event attachment not found")
        await opportunities_service.require_volunteer_event_audience(
            session, event, user_id
        )

    async def is_event_attachment(file: File) -> bool:
        return file.id == file_id and file.deleted_at is None

    return await files.create_domain_download_url(
        file_id, actor=file_actor, authorize=is_event_attachment
    )
