import uuid
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select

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
from app.modules.resource_categories.models import ResourceCategory
from app.modules.resources import repositories as repo
from app.modules.resources.schemas import (
    AttachmentInput,
    ReferenceRead,
    ResourceCreate,
    ResourceOptions,
    ResourceRead,
    ResourceStatus,
    ResourceSummary,
    ResourceUpdate,
)
from app.modules.resources.services import resources as service
from app.modules.roles.models import Role
from app.modules.roles.repositories.roles import (
    audience_role_available,
    audience_role_ids,
)
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    pagination_params,
)

router = APIRouter(prefix="/api/v1/resources", tags=["resources"])


def private(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"


async def can_view(files: FileService, actor: FileActor, row) -> bool:
    if "resources.read" in actor.permissions:
        return True
    if row.status != "ACTIVE":
        return False
    return row.access_all or bool(
        {item.role_id for item in row.roles}
        & await audience_role_ids(files.db, actor.user_id)
    )


@router.get("/options", response_model=ApiResponse[ResourceOptions])
async def options(
    response: Response,
    actor: FileActor = Depends(
        require_any_file_permission(
            "resources.read", "resources.create", "resources.update"
        )
    ),
    files: FileService = Depends(get_file_service),
):
    if not actor.permissions & {
        "resources.read",
        "resources.create",
        "resources.update",
    }:
        raise HTTPException(403, "Resource management permission is required")
    private(response)
    categories = list(
        (
            await files.db.scalars(
                select(ResourceCategory)
                .where(ResourceCategory.is_active.is_(True))
                .order_by(ResourceCategory.name)
                .limit(500)
            )
        ).all()
    )
    roles = list(
        (
            await files.db.scalars(
                select(Role)
                .where(
                    audience_role_available(),
                )
                .order_by(Role.name)
                .limit(20)
            )
        ).all()
    )
    role_labels = {"CLUSTER_COORDINATOR": "School Coordinator"}
    policy = files.policies.get("RESOURCE_ATTACHMENT")
    return ApiResponse(
        data=ResourceOptions(
            categories=[
                ReferenceRead(id=item.id, name=item.name) for item in categories
            ],
            roles=[
                ReferenceRead(
                    id=item.id,
                    code=item.code,
                    name=role_labels.get(item.code, item.name),
                )
                for item in roles
            ],
            attachment={
                "purpose": policy.purpose,
                "max_size_bytes": policy.max_size_bytes,
                "mime_types": sorted(policy.allowed_mime_types),
            },
        )
    )


@router.get("", response_model=PaginatedApiResponse[ResourceSummary])
async def list_resources(
    response: Response,
    pagination: PaginationParams = Depends(pagination_params),
    search: str | None = Query(None, max_length=200),
    status: ResourceStatus | None = None,
    category_id: uuid.UUID | None = None,
    material_type: Literal["DOCUMENTS", "VIDEOS", "PLATFORMS", "ANY"] | None = None,
    sort_by: Literal["name", "resource_date", "created_at"] = "created_at",
    sort_order: Literal["asc", "desc"] = "desc",
    actor: FileActor = Depends(get_file_actor),
    files: FileService = Depends(get_file_service),
):
    private(response)
    manage = "resources.read" in actor.permissions
    rows, meta = await repo.list_rows(
        files.db,
        pagination,
        manage=manage,
        role_ids=await audience_role_ids(files.db, actor.user_id),
        search=search,
        status=status.value if status else None,
        category_id=category_id,
        sort_by=sort_by,
        sort_order=sort_order,
        material_type=material_type,
    )
    return PaginatedApiResponse(
        data=[await service.summary(files.db, row) for row in rows], meta=meta
    )


@router.get("/categories", response_model=PaginatedApiResponse[ReferenceRead])
async def list_filter_categories(
    response: Response,
    pagination: PaginationParams = Depends(pagination_params),
    search: str | None = Query(None, max_length=200),
    actor: FileActor = Depends(get_file_actor),
    files: FileService = Depends(get_file_service),
):
    private(response)
    categories, meta = await repo.list_visible_categories(
        files.db,
        pagination,
        manage="resources.read" in actor.permissions,
        role_ids=await audience_role_ids(files.db, actor.user_id),
        search=search,
    )
    return PaginatedApiResponse(
        data=[
            ReferenceRead(id=category.id, name=category.name) for category in categories
        ],
        meta=meta,
    )


@router.get("/{resource_id}", response_model=ApiResponse[ResourceRead])
async def get_resource(
    resource_id: uuid.UUID,
    response: Response,
    actor: FileActor = Depends(get_file_actor),
    files: FileService = Depends(get_file_service),
):
    private(response)
    row = await service.retrieve(files.db, resource_id)
    if not await can_view(files, actor, row):
        raise HTTPException(404, "Resource not found")
    return ApiResponse(data=await service.read(files.db, row))


@router.post("", status_code=201, response_model=ApiResponse[ResourceRead])
async def create_resource(
    data: ResourceCreate,
    response: Response,
    actor: FileActor = Depends(require_file_permission("resources.create")),
    files: FileService = Depends(get_file_service),
):
    private(response)
    row = await service.create(files, actor, data)
    return ApiResponse(
        data=await service.read(files.db, row), message="Resource created"
    )


@router.patch("/{resource_id}", response_model=ApiResponse[ResourceRead])
async def update_resource(
    resource_id: uuid.UUID,
    data: ResourceUpdate,
    response: Response,
    actor: FileActor = Depends(require_file_permission("resources.update")),
    files: FileService = Depends(get_file_service),
):
    private(response)
    row = await service.update(files, actor, resource_id, data)
    return ApiResponse(
        data=await service.read(files.db, row), message="Resource updated"
    )


@router.delete("/{resource_id}", status_code=204)
async def delete_resource(
    resource_id: uuid.UUID,
    actor: FileActor = Depends(require_file_permission("resources.delete")),
    files: FileService = Depends(get_file_service),
):
    await service.remove(files, actor, resource_id)
    return Response(status_code=204, headers={"Cache-Control": "no-store"})


@router.post("/{resource_id}/archive", response_model=ApiResponse[ResourceRead])
async def archive_resource(
    resource_id: uuid.UUID,
    response: Response,
    actor: FileActor = Depends(require_file_permission("resources.archive")),
    files: FileService = Depends(get_file_service),
):
    private(response)
    row = await service.archive(files, actor, resource_id)
    return ApiResponse(
        data=await service.read(files.db, row), message="Resource archived"
    )


@router.post("/{resource_id}/restore", response_model=ApiResponse[ResourceRead])
async def restore_resource(
    resource_id: uuid.UUID,
    response: Response,
    actor: FileActor = Depends(require_file_permission("resources.archive")),
    files: FileService = Depends(get_file_service),
):
    private(response)
    row = await service.restore(files, actor, resource_id)
    return ApiResponse(
        data=await service.read(files.db, row), message="Resource restored"
    )


@router.post(
    "/{resource_id}/attachments",
    status_code=201,
    response_model=ApiResponse[ResourceRead],
)
async def add_attachment(
    resource_id: uuid.UUID,
    data: AttachmentInput,
    response: Response,
    actor: FileActor = Depends(require_file_permission("resources.update")),
    files: FileService = Depends(get_file_service),
):
    actor.require("resources.update")
    private(response)
    async with service.write(files.db):
        row = await service.retrieve(files.db, resource_id, lock=True)
        if row.status == "ARCHIVED":
            raise HTTPException(409, "Restore the resource before adding attachments")
        await service.attach(files, actor, row, data.file_id)
        await service.audit(
            files.db,
            actor,
            row,
            "resource_updated",
            {"changed_fields": ["attachments"]},
        )
    row = await service.retrieve(files.db, resource_id)
    return ApiResponse(
        data=await service.read(files.db, row), message="Attachment added"
    )


async def attachment_download(
    resource_id: uuid.UUID,
    attachment_id: uuid.UUID | None,
    actor: FileActor,
    files: FileService,
):
    async with service.write(files.db):
        row = await service.retrieve(files.db, resource_id, lock=True)
        if not await can_view(files, actor, row):
            raise HTTPException(404, "Attachment not found")
        attachments = sorted(
            row.attachments, key=lambda item: (item.created_at, item.id)
        )
        attachment = next(
            (
                item
                for item in attachments
                if attachment_id is None or item.id == attachment_id
            ),
            None,
        )
        if attachment is None:
            raise HTTPException(404, "Attachment not found")

        async def authorize(file: File) -> bool:
            return (
                file.id == attachment.file_id
                and file.purpose == "RESOURCE_ATTACHMENT"
                and not file.is_temporary
            )

        return await files.create_domain_download_url(
            attachment.file_id, actor=actor, authorize=authorize
        )


@router.get("/{resource_id}/download", response_model=ApiResponse[DownloadResponse])
async def download_primary_attachment(
    resource_id: uuid.UUID,
    response: Response,
    actor: FileActor = Depends(get_file_actor),
    files: FileService = Depends(get_file_service),
):
    private(response)
    return ApiResponse(data=await attachment_download(resource_id, None, actor, files))


@router.get(
    "/{resource_id}/attachments/{attachment_id}",
    response_model=ApiResponse[DownloadResponse],
)
async def download_attachment(
    resource_id: uuid.UUID,
    attachment_id: uuid.UUID,
    response: Response,
    actor: FileActor = Depends(get_file_actor),
    files: FileService = Depends(get_file_service),
):
    private(response)
    return ApiResponse(
        data=await attachment_download(resource_id, attachment_id, actor, files)
    )
