from datetime import UTC, datetime
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import exists, select

from app.integrations.object_storage.exceptions import ObjectStorageError
from app.modules.events.models import Event
from app.modules.events.repositories import public as repositories
from app.modules.events.schemas.event import PublicEventDetail, PublicEventSummary
from app.modules.events.services.report_export import _plain
from app.modules.files.constants import GENERAL_PRIVATE_IMAGE
from app.modules.files.models import File
from app.modules.files.services import FileService


async def _banner_url(files: FileService, event_id: UUID, file_id: UUID | None):
    if file_id is None:
        return None

    async def authorize(file: File) -> bool:
        if (
            file.purpose != GENERAL_PRIVATE_IMAGE
            or file.detected_mime_type not in {"image/jpeg", "image/png"}
            or file.deleted_at is not None
            or file.is_temporary
        ):
            return False
        return bool(
            await files.db.scalar(
                select(
                    exists().where(
                        Event.id == event_id,
                        Event.banner_file_id == file.id,
                        repositories.public_event_visibility(datetime.now(UTC)),
                    )
                )
            )
        )

    try:
        download = await files.create_domain_download_url(
            file_id, actor=None, authorize=authorize
        )
    except (HTTPException, ObjectStorageError):
        return None
    return download.download_url


async def upcoming(files: FileService, pagination):
    rows, meta = await repositories.public_upcoming_events(
        files.db, pagination, now=datetime.now(UTC)
    )
    return [
        PublicEventSummary(
            **row, banner_url=await _banner_url(files, row.id, row.banner_file_id)
        )
        for row in rows
    ], meta


async def detail(files: FileService, event_id: UUID):
    now = datetime.now(UTC)
    row = await repositories.public_event_detail(files.db, event_id, now=now)
    if row is None:
        raise HTTPException(404, "Event unavailable")
    values = dict(row)
    values["description"] = _plain(row.description) or None
    values["venue_name"] = _plain(row.venue_name) or None
    return PublicEventDetail(
        **values,
        registration_open=row.registration_closes_at >= now,
        banner_url=await _banner_url(files, row.id, row.banner_file_id),
    )
