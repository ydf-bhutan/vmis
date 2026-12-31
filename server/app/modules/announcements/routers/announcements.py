import uuid
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response

from app.modules.announcements.repositories import announcements as repo
from app.modules.announcements.repositories.announcements import audience_choices
from app.modules.announcements.routers.common import can_view, in_audience, private
from app.modules.announcements.schemas.announcement import (
    AnnouncementCreate,
    AnnouncementFeed,
    AnnouncementRead,
    AnnouncementReader,
    AnnouncementStatus,
    AnnouncementSummary,
    AnnouncementUpdate,
    AudienceOptions,
    AudienceReference,
    MarkAllReadResult,
    ScheduleInput,
)
from app.modules.announcements.services import (
    announcement_rules as announcement_rules_service,
)
from app.modules.announcements.services import (
    announcement_views as announcement_views_service,
)
from app.modules.announcements.services import announcements as announcements_service
from app.modules.announcements.services import publishing as publishing_service
from app.modules.announcements.services.audience import actor_scope
from app.modules.files.policies.access import FileActor
from app.modules.files.routers.dependencies import (
    get_file_actor,
    get_file_service,
    require_any_file_permission,
    require_file_permission,
)
from app.modules.files.services.files import FileService
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    pagination_params,
)

router = APIRouter(prefix="/api/v1/announcements", tags=["announcements"])


@router.get("/options", response_model=ApiResponse[AudienceOptions])
async def options(
    response: Response,
    actor: FileActor = Depends(
        require_any_file_permission(
            "announcements.read", "announcements.create", "announcements.update"
        )
    ),
    files: FileService = Depends(get_file_service),
):
    if not actor.permissions & {"announcements.create", "announcements.update"}:
        raise HTTPException(403, "Announcement management permission is required")
    private(response)
    db = files.db
    roles, locations, organizations = await audience_choices(db)
    refs = lambda rows: [
        AudienceReference(id=item.id, code=getattr(item, "code", None), name=item.name)
        for item in rows
    ]
    role_labels = {"CLUSTER_COORDINATOR": "School Coordinator"}
    return ApiResponse(
        data=AudienceOptions(
            roles=[
                AudienceReference(
                    id=item.id,
                    code=item.code,
                    name=role_labels.get(item.code, item.name),
                )
                for item in roles
            ],
            locations=refs(locations),
            organizations=refs(organizations),
            attachment={
                "purpose": "ANNOUNCEMENT_ATTACHMENT",
                "max_size_bytes": files.policies.get(
                    "ANNOUNCEMENT_ATTACHMENT"
                ).max_size_bytes,
                "mime_types": ["application/pdf", "image/jpeg", "image/png"],
            },
        )
    )


@router.get("", response_model=PaginatedApiResponse[AnnouncementSummary])
async def list_announcements(
    response: Response,
    pagination: PaginationParams = Depends(pagination_params),
    search: str | None = Query(None, max_length=200),
    status: AnnouncementStatus | None = None,
    audience: Literal["ALL", "TARGETED"] | None = None,
    sort_order: Literal["asc", "desc"] = "desc",
    unread_only: bool = False,
    actor: FileActor = Depends(get_file_actor),
    files: FileService = Depends(get_file_service),
):
    private(response)
    manage = "announcements.read" in actor.permissions
    scope = await actor_scope(files, actor)
    since = None if manage else await repo.unread_since(files.db, actor.user_id)
    rows, meta = await repo.list_rows(
        files.db,
        pagination,
        manage=manage,
        role_ids=scope[0],
        location_ids=scope[1],
        organization_ids=scope[2],
        search=search,
        status=status.value if status else None,
        audience=audience,
        sort_order=sort_order,
        unread_for=(actor.user_id, since) if unread_only and since else None,
    )
    # Managers see every status here, so unread markers belong to the reader list.
    read = (
        {}
        if manage
        else await repo.receipts(files.db, actor.user_id, [row.id for row in rows])
    )
    return PaginatedApiResponse(
        data=[
            await announcement_views_service.summary(
                files.db,
                row,
                include_management=manage,
                is_unread=since is not None
                and announcement_views_service.counts_as_unread(
                    row, read.get(row.id), since
                ),
            )
            for row in rows
        ],
        meta=meta,
    )


@router.get("/feed", response_model=ApiResponse[AnnouncementFeed])
async def announcement_feed(
    response: Response,
    limit: int = Query(3, ge=1, le=10),
    actor: FileActor = Depends(get_file_actor),
    files: FileService = Depends(get_file_service),
):
    """What this account should notice: its unread count and latest news."""
    private(response)
    scope = await actor_scope(files, actor)
    since = await repo.unread_since(files.db, actor.user_id)
    count, latest, pinned, recent = await repo.feed(
        files.db, actor.user_id, scope, since=since, limit=limit
    )
    read = await repo.receipts(
        files.db, actor.user_id, [row.id for row in [*pinned, *recent]]
    )

    async def item(row):
        return await announcement_views_service.summary(
            files.db,
            row,
            include_management=False,
            is_unread=announcement_views_service.counts_as_unread(
                row, read.get(row.id), since
            ),
        )

    return ApiResponse(
        data=AnnouncementFeed(
            unread_count=count,
            latest_unread=(
                await announcement_views_service.summary(
                    files.db, latest, include_management=False, is_unread=True
                )
                if latest
                else None
            ),
            pinned=[await item(row) for row in pinned],
            recent=[await item(row) for row in recent],
        )
    )


@router.post("/read-all", response_model=ApiResponse[MarkAllReadResult])
async def mark_all_read(
    response: Response,
    actor: FileActor = Depends(get_file_actor),
    files: FileService = Depends(get_file_service),
):
    private(response)
    scope = await actor_scope(files, actor)
    since = await repo.unread_since(files.db, actor.user_id)
    async with announcement_rules_service.write(files.db):
        marked = await repo.mark_all_read(files.db, actor.user_id, scope, since=since)
    return ApiResponse(
        data=MarkAllReadResult(marked=marked), message="Announcements marked as read"
    )


@router.get("/{announcement_id}", response_model=ApiResponse[AnnouncementRead])
async def get_announcement(
    announcement_id: uuid.UUID,
    response: Response,
    actor: FileActor = Depends(get_file_actor),
    files: FileService = Depends(get_file_service),
):
    private(response)
    row = await announcement_rules_service.retrieve(files.db, announcement_id)
    reader = await in_audience(files, actor, row)
    manage = "announcements.read" in actor.permissions
    if not (reader or manage):
        raise HTTPException(404, "Announcement not found")
    read_at = (
        (await repo.receipts(files.db, actor.user_id, [row.id])).get(row.id)
        if reader
        else None
    )
    is_unread = reader and announcement_views_service.counts_as_unread(
        row, read_at, await repo.unread_since(files.db, actor.user_id)
    )
    return ApiResponse(
        data=await announcement_views_service.read(
            files.db,
            row,
            include_management=manage,
            is_unread=is_unread,
            read_at=read_at,
        )
    )


@router.post("/{announcement_id}/read", status_code=204)
async def mark_read(
    announcement_id: uuid.UUID,
    actor: FileActor = Depends(get_file_actor),
    files: FileService = Depends(get_file_service),
):
    """Record that this reader opened it. Repeat calls keep the first time."""
    row = await announcement_rules_service.retrieve(files.db, announcement_id)
    if not await can_view(files, actor, row):
        raise HTTPException(404, "Announcement not found")
    # A manager previewing an announcement meant for others is not a reader.
    if await in_audience(files, actor, row):
        async with announcement_rules_service.write(files.db):
            await repo.mark_read(files.db, row.id, actor.user_id)
    return Response(status_code=204, headers={"Cache-Control": "no-store"})


@router.get(
    "/{announcement_id}/readers",
    response_model=PaginatedApiResponse[AnnouncementReader],
)
async def list_readers(
    announcement_id: uuid.UUID,
    response: Response,
    pagination: PaginationParams = Depends(pagination_params),
    actor: FileActor = Depends(require_file_permission("announcements.read")),
    files: FileService = Depends(get_file_service),
):
    private(response)
    await announcement_rules_service.retrieve(files.db, announcement_id)
    rows, meta = await repo.readers(files.db, announcement_id, pagination)
    return PaginatedApiResponse(
        data=[AnnouncementReader.model_validate(dict(row)) for row in rows],
        meta=meta,
    )


@router.post("", status_code=201, response_model=ApiResponse[AnnouncementRead])
async def create_announcement(
    data: AnnouncementCreate,
    response: Response,
    actor: FileActor = Depends(require_file_permission("announcements.create")),
    files: FileService = Depends(get_file_service),
):
    private(response)
    return ApiResponse(
        data=await announcement_views_service.read(
            files.db, await announcements_service.create(files, actor, data)
        ),
        message="Announcement created",
    )


@router.patch("/{announcement_id}", response_model=ApiResponse[AnnouncementRead])
async def update_announcement(
    announcement_id: uuid.UUID,
    data: AnnouncementUpdate,
    response: Response,
    actor: FileActor = Depends(require_file_permission("announcements.update")),
    files: FileService = Depends(get_file_service),
):
    private(response)
    return ApiResponse(
        data=await announcement_views_service.read(
            files.db,
            await announcements_service.update(files, actor, announcement_id, data),
        ),
        message="Announcement updated",
    )


@router.post("/{announcement_id}/publish", response_model=ApiResponse[AnnouncementRead])
async def publish_announcement(
    announcement_id: uuid.UUID,
    response: Response,
    actor: FileActor = Depends(require_file_permission("announcements.publish")),
    files: FileService = Depends(get_file_service),
):
    private(response)
    return ApiResponse(
        data=await announcement_views_service.read(
            files.db, await publishing_service.publish(files, actor, announcement_id)
        ),
        message="Announcement published",
    )


@router.delete("/{announcement_id}", status_code=204)
async def delete_announcement(
    announcement_id: uuid.UUID,
    actor: FileActor = Depends(require_file_permission("announcements.delete")),
    files: FileService = Depends(get_file_service),
):
    await announcements_service.remove(files, actor, announcement_id)
    return Response(status_code=204, headers={"Cache-Control": "no-store"})


@router.post(
    "/{announcement_id}/schedule", response_model=ApiResponse[AnnouncementRead]
)
async def schedule_announcement(
    announcement_id: uuid.UUID,
    data: ScheduleInput,
    response: Response,
    actor: FileActor = Depends(require_file_permission("announcements.publish")),
    files: FileService = Depends(get_file_service),
):
    private(response)
    return ApiResponse(
        data=await announcement_views_service.read(
            files.db,
            await publishing_service.schedule(
                files, actor, announcement_id, data.scheduled_at
            ),
        ),
        message="Announcement scheduled",
    )


@router.post(
    "/{announcement_id}/cancel-schedule", response_model=ApiResponse[AnnouncementRead]
)
async def cancel_schedule(
    announcement_id: uuid.UUID,
    response: Response,
    actor: FileActor = Depends(require_file_permission("announcements.publish")),
    files: FileService = Depends(get_file_service),
):
    private(response)
    return ApiResponse(
        data=await announcement_views_service.read(
            files.db,
            await publishing_service.cancel_schedule(files, actor, announcement_id),
        ),
        message="Schedule cancelled",
    )


@router.post("/{announcement_id}/archive", response_model=ApiResponse[AnnouncementRead])
async def archive_announcement(
    announcement_id: uuid.UUID,
    response: Response,
    actor: FileActor = Depends(require_file_permission("announcements.archive")),
    files: FileService = Depends(get_file_service),
):
    private(response)
    return ApiResponse(
        data=await announcement_views_service.read(
            files.db, await publishing_service.archive(files, actor, announcement_id)
        ),
        message="Announcement archived",
    )
