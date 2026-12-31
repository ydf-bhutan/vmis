import uuid

from fastapi import APIRouter, Depends, HTTPException, Response

from app.modules.announcements.routers.common import can_view, private
from app.modules.announcements.schemas.announcement import (
    MAX_ATTACHMENTS,
    AnnouncementRead,
    AttachmentInput,
)
from app.modules.announcements.services import (
    announcement_rules as announcement_rules_service,
)
from app.modules.announcements.services import (
    announcement_views as announcement_views_service,
)
from app.modules.announcements.services import announcements as announcements_service
from app.modules.files.models import File
from app.modules.files.policies.access import FileActor
from app.modules.files.routers.dependencies import (
    get_file_actor,
    get_file_service,
    require_file_permission,
)
from app.modules.files.schemas.file import DownloadResponse
from app.modules.files.services.files import FileService
from app.shared import ApiResponse

router = APIRouter(prefix="/api/v1/announcements", tags=["announcements"])


@router.post(
    "/{announcement_id}/attachments",
    status_code=201,
    response_model=ApiResponse[AnnouncementRead],
)
async def add_attachment(
    announcement_id: uuid.UUID,
    data: AttachmentInput,
    response: Response,
    actor: FileActor = Depends(require_file_permission("announcements.update")),
    files: FileService = Depends(get_file_service),
):
    actor.require("announcements.update")
    private(response)
    async with announcement_rules_service.write(files.db):
        row = await announcement_rules_service.retrieve(
            files.db, announcement_id, lock=True
        )
        # The same rules as editing: anything but archived, publishers for live ones.
        if row.status == "ARCHIVED":
            raise HTTPException(409, "Archived announcements cannot be edited")
        if row.status != "DRAFT":
            actor.require("announcements.publish")
        if len(row.attachments) >= MAX_ATTACHMENTS:
            raise HTTPException(
                422, f"An announcement can have at most {MAX_ATTACHMENTS} attachments"
            )
        await announcements_service.attach(files, actor, row, data.file_id)
        if row.status == "PUBLISHED":
            row.edited_at = announcement_rules_service.now()
        await announcement_rules_service.audit(
            files.db,
            actor.user_id,
            row,
            "announcement_updated",
            {"fields": ["attachments"]},
        )
    return ApiResponse(
        data=await announcement_views_service.read(
            files.db,
            await announcement_rules_service.retrieve(files.db, announcement_id),
        ),
        message="Attachment added",
    )


@router.get(
    "/{announcement_id}/attachments/{attachment_id}",
    response_model=ApiResponse[DownloadResponse],
)
async def download_attachment(
    announcement_id: uuid.UUID,
    attachment_id: uuid.UUID,
    response: Response,
    preview: bool = False,
    actor: FileActor = Depends(get_file_actor),
    files: FileService = Depends(get_file_service),
):
    private(response)
    async with announcement_rules_service.write(files.db):
        row = await announcement_rules_service.retrieve(
            files.db, announcement_id, lock=True
        )
        if not await can_view(files, actor, row):
            raise HTTPException(404, "Attachment not found")
        attachment = next(
            (item for item in row.attachments if item.id == attachment_id), None
        )
        if attachment is None:
            raise HTTPException(404, "Attachment not found")

        async def authorize(file: File) -> bool:
            return (
                file.id == attachment.file_id
                and file.purpose == "ANNOUNCEMENT_ATTACHMENT"
                and not file.is_temporary
            )

        result = await files.create_domain_download_url(
            attachment.file_id, actor=actor, authorize=authorize, preview=preview
        )
    return ApiResponse(data=result)
