import uuid
from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select

from app.modules.announcements import repositories as repo
from app.modules.announcements.schemas import (
    AnnouncementCreate,
    AnnouncementRead,
    AnnouncementStatus,
    AnnouncementSummary,
    AnnouncementUpdate,
    AttachmentInput,
    AudienceOptions,
    AudienceReference,
    ScheduleInput,
)
from app.modules.announcements.services import announcements as service
from app.modules.coordinators.models import (
    AdministrativeAreaCoordinatorAssignment,
    OrganizationCoordinatorAssignment,
)
from app.modules.files.models import File
from app.modules.files.policies.access import FileActor
from app.modules.files.routers.dependencies import (
    get_file_actor,
    get_file_service,
    require_any_file_permission,
    require_file_permission,
)
from app.modules.files.schemas import DownloadResponse
from app.modules.files.services.files import FileService
from app.modules.locations.models import Location, LocationType
from app.modules.organizations.models import Organization, OrganizationMembership
from app.modules.roles.models import Role, UserRole
from app.modules.users.models import UserProfile
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    pagination_params,
)

router = APIRouter(prefix="/api/v1/announcements", tags=["announcements"])


def private(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"


async def actor_scope(files: FileService, actor: FileActor):
    db, stamp = files.db, datetime.now(UTC)
    role_ids = set(
        (
            await db.scalars(
                select(UserRole.role_id)
                .join(Role, Role.id == UserRole.role_id)
                .where(
                    UserRole.user_id == actor.user_id,
                    Role.is_active.is_(True),
                    (UserRole.expires_at.is_(None) | (UserRole.expires_at > stamp)),
                )
            )
        ).all()
    )
    organization_ids = set(
        (
            await db.scalars(
                select(OrganizationMembership.organization_id).where(
                    OrganizationMembership.user_id == actor.user_id,
                    OrganizationMembership.status == "ACTIVE",
                )
            )
        ).all()
    )
    organization_ids.update(
        (
            await db.scalars(
                select(OrganizationCoordinatorAssignment.organization_id).where(
                    OrganizationCoordinatorAssignment.user_id == actor.user_id,
                    OrganizationCoordinatorAssignment.is_active.is_(True),
                    OrganizationCoordinatorAssignment.ended_at.is_(None),
                )
            )
        ).all()
    )
    location_ids = set(
        (
            await db.scalars(
                select(
                    AdministrativeAreaCoordinatorAssignment.administrative_area_id
                ).where(
                    AdministrativeAreaCoordinatorAssignment.user_id == actor.user_id,
                    AdministrativeAreaCoordinatorAssignment.is_active.is_(True),
                    AdministrativeAreaCoordinatorAssignment.ended_at.is_(None),
                )
            )
        ).all()
    )
    profile_location = await db.scalar(
        select(UserProfile.location_id).where(UserProfile.user_id == actor.user_id)
    )
    location_seeds = set(location_ids)
    if profile_location:
        location_seeds.add(profile_location)
    if organization_ids:
        organization_locations = (
            await db.scalars(
                select(Organization.location_id).where(
                    Organization.id.in_(organization_ids),
                    Organization.location_id.is_not(None),
                )
            )
        ).all()
        location_seeds.update(
            value for value in organization_locations if value is not None
        )
    for seed in location_seeds:
        current = seed
        for _ in range(12):
            if current is None:
                break
            location_ids.add(current)
            current = await db.scalar(
                select(Location.parent_id).where(Location.id == current)
            )
    return role_ids, location_ids, organization_ids


async def can_view(files: FileService, actor: FileActor, row) -> bool:
    if "announcements.read" in actor.permissions:
        return True
    if (
        row.status != "PUBLISHED"
        or not row.published_at
        or row.published_at > datetime.now(UTC)
    ):
        return False
    role_ids, location_ids, organization_ids = await actor_scope(files, actor)
    role_targets = {item.role_id for item in row.roles}
    location_targets = {item.location_id for item in row.locations}
    organization_targets = {item.organization_id for item in row.organizations}
    return row.target_all or (
        (not role_targets or bool(role_targets & role_ids))
        and (not location_targets or bool(location_targets & location_ids))
        and (not organization_targets or bool(organization_targets & organization_ids))
    )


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
    roles = list(
        (
            await files.db.scalars(
                select(Role)
                .where(
                    Role.is_active.is_(True),
                    Role.code.in_(
                        {
                            "VOLUNTEER",
                            "CLUSTER_COORDINATOR",
                            "DZONGKHAG_COORDINATOR",
                            "ADMIN",
                        }
                    ),
                )
                .order_by(Role.name)
                .limit(100)
            )
        ).all()
    )
    locations = list(
        (
            await files.db.scalars(
                select(Location)
                .join(LocationType, LocationType.id == Location.location_type_id)
                .where(Location.is_active.is_(True), LocationType.code == "DZONGKHAG")
                .order_by(Location.name)
                .limit(100)
            )
        ).all()
    )
    organizations = list(
        (
            await files.db.scalars(
                select(Organization)
                .where(Organization.status == "ACTIVE")
                .order_by(Organization.name)
                .limit(500)
            )
        ).all()
    )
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
    actor: FileActor = Depends(get_file_actor),
    files: FileService = Depends(get_file_service),
):
    private(response)
    manage = "announcements.read" in actor.permissions
    scope = await actor_scope(files, actor)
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
    )
    return PaginatedApiResponse(
        data=[
            await service.summary(files.db, row, include_management=manage)
            for row in rows
        ],
        meta=meta,
    )


@router.get("/{announcement_id}", response_model=ApiResponse[AnnouncementRead])
async def get_announcement(
    announcement_id: uuid.UUID,
    response: Response,
    actor: FileActor = Depends(get_file_actor),
    files: FileService = Depends(get_file_service),
):
    private(response)
    row = await service.retrieve(files.db, announcement_id)
    if not await can_view(files, actor, row):
        raise HTTPException(404, "Announcement not found")
    return ApiResponse(
        data=await service.read(
            files.db,
            row,
            include_management="announcements.read" in actor.permissions,
        )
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
        data=await service.read(files.db, await service.create(files, actor, data)),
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
        data=await service.read(
            files.db, await service.update(files, actor, announcement_id, data)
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
        data=await service.read(
            files.db, await service.publish(files, actor, announcement_id)
        ),
        message="Announcement published",
    )


@router.delete("/{announcement_id}", status_code=204)
async def delete_announcement(
    announcement_id: uuid.UUID,
    actor: FileActor = Depends(require_file_permission("announcements.delete")),
    files: FileService = Depends(get_file_service),
):
    await service.remove(files, actor, announcement_id)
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
        data=await service.read(
            files.db,
            await service.schedule(files, actor, announcement_id, data.scheduled_at),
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
        data=await service.read(
            files.db, await service.cancel_schedule(files, actor, announcement_id)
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
        data=await service.read(
            files.db, await service.archive(files, actor, announcement_id)
        ),
        message="Announcement archived",
    )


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
    async with service.write(files.db):
        row = await service.retrieve(files.db, announcement_id, lock=True)
        if row.status != "DRAFT":
            raise HTTPException(409, "Attachments can only be added to drafts")
        await service.attach(files, actor, row, data.file_id)
    return ApiResponse(
        data=await service.read(
            files.db, await service.retrieve(files.db, announcement_id)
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
    actor: FileActor = Depends(get_file_actor),
    files: FileService = Depends(get_file_service),
):
    private(response)
    async with service.write(files.db):
        row = await service.retrieve(files.db, announcement_id, lock=True)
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
            attachment.file_id, actor=actor, authorize=authorize
        )
    return ApiResponse(data=result)
