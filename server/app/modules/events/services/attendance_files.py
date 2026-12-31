import uuid
from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.services.capture import capture
from app.modules.events.models import EventSession, EventSessionFile
from app.modules.events.repositories import events as events_repo
from app.modules.events.schemas import EventSessionAttachmentRead
from app.modules.events.services import attendance as attendance_service
from app.modules.events.services import attendance_records as attendance_records_service
from app.modules.events.services import event_access as event_access_service
from app.modules.files.constants import GENERAL_PRIVATE_DOCUMENT, FileStatus
from app.modules.files.models import File
from app.modules.files.policies.access import FileActor
from app.modules.files.schemas.file import DownloadResponse
from app.modules.files.services.files import FileService


async def list_attendance_files(
    session: AsyncSession,
    event_id: uuid.UUID,
    session_id: uuid.UUID,
    actor_id: uuid.UUID,
) -> list[EventSessionAttachmentRead]:
    event = await events_repo.get_event(session, event_id)
    if event is None or session_id not in {item.id for item in event.sessions}:
        raise HTTPException(404, "Event day not found")
    from app.modules.permissions.repositories import get_user_permission_codes

    if "events.read" not in await get_user_permission_codes(session, actor_id):
        raise HTTPException(403, "Missing required permission: events.read")
    is_admin, can_review = await event_access_service.event_visibility_context(
        session, actor_id
    )
    await event_access_service.require_event_visible(
        session,
        event,
        actor_id,
        is_admin=is_admin,
        can_review=can_review,
        read_only=True,
    )
    rows = await session.execute(
        select(EventSessionFile, File)
        .join(File, File.id == EventSessionFile.file_id)
        .where(
            EventSessionFile.event_session_id == session_id,
            File.status == FileStatus.READY,
            File.deleted_at.is_(None),
            File.purpose == GENERAL_PRIVATE_DOCUMENT,
            File.size_bytes.is_not(None),
        )
        .order_by(EventSessionFile.created_at.desc(), EventSessionFile.file_id)
    )
    return [
        EventSessionAttachmentRead(
            file_id=file_row.id,
            original_filename=file_row.original_filename,
            mime_type=file_row.detected_mime_type or "application/octet-stream",
            size_bytes=file_row.size_bytes,
            uploaded_at=link.created_at,
        )
        for link, file_row in rows
        if file_row.size_bytes is not None
    ]


async def attach_attendance_file(
    session: AsyncSession,
    files: FileService,
    file_actor: FileActor,
    *,
    event_id: uuid.UUID,
    session_id: uuid.UUID,
    file_id: uuid.UUID,
    actor_id: uuid.UUID,
) -> EventSessionAttachmentRead:
    event = await events_repo.get_event(session, event_id, lock=True)
    if event is None or session_id not in {item.id for item in event.sessions}:
        raise HTTPException(404, "Event day not found")
    await event_access_service.require_event_management_access(session, event, actor_id)
    attendance_records_service.require_records_not_finalized(event)
    locked_event_session = await session.scalar(
        select(EventSession)
        .where(EventSession.id == session_id, EventSession.event_id == event_id)
        .with_for_update()
    )
    if locked_event_session is None:
        raise HTTPException(404, "Event day not found")
    link = await session.get(EventSessionFile, (session_id, file_id))
    if link is None:
        attachment_count = await session.scalar(
            select(func.count())
            .select_from(EventSessionFile)
            .where(EventSessionFile.event_session_id == session_id)
        )
        if (
            attachment_count or 0
        ) >= attendance_service.MAX_EVENT_SESSION_ATTENDANCE_FILES:
            raise HTTPException(
                409,
                "This event day already has the maximum of 10 attendance files",
            )
    file_row = await files.require_attachable_file(
        file_actor,
        file_id,
        allowed_purposes={GENERAL_PRIVATE_DOCUMENT},
    )
    if (
        file_row.detected_mime_type
        not in {"application/pdf", "image/jpeg", "image/png"}
        or not file_row.size_bytes
        or file_row.size_bytes > 10 * 1024 * 1024
    ):
        raise HTTPException(
            422, "Attendance evidence must be a PDF, PNG or JPEG up to 10 MB"
        )
    file_row = await files.promote_file(
        file_actor,
        file_id,
        allowed_purposes={GENERAL_PRIVATE_DOCUMENT},
    )
    assert file_row.detected_mime_type is not None and file_row.size_bytes is not None
    link = await session.get(EventSessionFile, (session_id, file_row.id))
    if link is None:
        link = EventSessionFile(
            event_session_id=session_id,
            file_id=file_row.id,
            uploaded_by_user_id=actor_id,
            created_at=datetime.now(UTC),
        )
        session.add(link)
        await capture(
            session,
            actor_user_id=actor_id,
            action="ATTENDANCE_FILE_ATTACHED",
            entity_type="event",
            entity_id=event.id,
            target={"name": event.title},
            changes={"session_id": str(session_id), "file_id": str(file_row.id)},
        )
        await session.commit()
    return EventSessionAttachmentRead(
        file_id=file_row.id,
        original_filename=file_row.original_filename,
        mime_type=file_row.detected_mime_type,
        size_bytes=file_row.size_bytes,
        uploaded_at=link.created_at,
    )


async def attendance_file_url(
    session: AsyncSession,
    files: FileService,
    file_actor: FileActor,
    *,
    event_id: uuid.UUID,
    session_id: uuid.UUID,
    file_id: uuid.UUID,
    actor_id: uuid.UUID,
) -> DownloadResponse:
    event = await events_repo.get_event(session, event_id)
    is_attached = await session.scalar(
        select(EventSessionFile.event_session_id).where(
            EventSessionFile.event_session_id == session_id,
            EventSessionFile.file_id == file_id,
        )
    )
    if (
        event is None
        or session_id not in {item.id for item in event.sessions}
        or is_attached is None
    ):
        raise HTTPException(404, "Attendance file not found")
    from app.modules.permissions.repositories import get_user_permission_codes

    if "events.read" not in await get_user_permission_codes(session, actor_id):
        raise HTTPException(403, "Missing required permission: events.read")
    is_admin, can_review = await event_access_service.event_visibility_context(
        session, actor_id
    )
    await event_access_service.require_event_visible(
        session,
        event,
        actor_id,
        is_admin=is_admin,
        can_review=can_review,
        read_only=True,
    )

    async def is_session_attendance_file(file_row: File) -> bool:
        return (
            file_row.id == file_id
            and file_row.purpose == GENERAL_PRIVATE_DOCUMENT
            and file_row.deleted_at is None
        )

    return await files.create_domain_download_url(
        file_id, actor=file_actor, authorize=is_session_attendance_file
    )
