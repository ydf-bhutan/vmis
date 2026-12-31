import uuid

from fastapi import APIRouter, Depends, Path, Response

from app.modules.files.policies.access import FileActor
from app.modules.files.repositories import files as repo
from app.modules.files.routers.dependencies import (
    get_file_actor,
    get_file_service,
    require_file_permission,
)
from app.modules.files.schemas.file import (
    DownloadResponse,
    FileMetadata,
    MultipartComplete,
    PartUrlResponse,
    StorageHealth,
    UploadCreate,
    UploadResponse,
)
from app.modules.files.services.files import FileService
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    pagination_params,
)

router = APIRouter(prefix="/api/v1/files", tags=["files"])


def private_response(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"


@router.get("/storage/health", response_model=ApiResponse[StorageHealth])
async def storage_health(
    response: Response,
    actor: FileActor = Depends(require_file_permission("files.manage")),
    service: FileService = Depends(get_file_service),
):
    actor.require("files.manage")
    private_response(response)
    await service.storage.health_check(service.settings.s3_private_bucket or "")
    return {"data": StorageHealth(status="healthy")}


@router.get("", response_model=PaginatedApiResponse[FileMetadata])
async def list_my_files(
    response: Response,
    actor: FileActor = Depends(require_file_permission("files.view_own")),
    service: FileService = Depends(get_file_service),
    pagination: PaginationParams = Depends(pagination_params),
):
    actor.require("files.view_own")
    private_response(response)
    rows, meta = await repo.list_owned(service.db, actor.user_id, pagination)
    return {"data": rows, "meta": meta}


@router.post("/uploads", status_code=201, response_model=ApiResponse[UploadResponse])
async def create_upload(
    data: UploadCreate,
    response: Response,
    actor: FileActor = Depends(require_file_permission("files.upload")),
    service: FileService = Depends(get_file_service),
):
    private_response(response)
    return {"data": await service.create_upload(actor, data)}


@router.post(
    "/uploads/{upload_session_id}/complete", response_model=ApiResponse[FileMetadata]
)
async def complete_upload(
    upload_session_id: uuid.UUID,
    response: Response,
    actor: FileActor = Depends(get_file_actor),
    service: FileService = Depends(get_file_service),
):
    private_response(response)
    return {"data": await service.complete_upload(actor, upload_session_id)}


@router.post(
    "/multipart/initiate", status_code=201, response_model=ApiResponse[UploadResponse]
)
async def initiate_multipart(
    data: UploadCreate,
    response: Response,
    actor: FileActor = Depends(require_file_permission("files.upload")),
    service: FileService = Depends(get_file_service),
):
    private_response(response)
    return {"data": await service.create_upload(actor, data, force_multipart=True)}


@router.post(
    "/multipart/{upload_session_id}/parts/{part_number}/presign",
    response_model=ApiResponse[PartUrlResponse],
)
async def presign_part(
    upload_session_id: uuid.UUID,
    response: Response,
    part_number: int = Path(ge=1, le=10000),
    actor: FileActor = Depends(get_file_actor),
    service: FileService = Depends(get_file_service),
):
    private_response(response)
    return {
        "data": await service.create_part_upload_url(
            actor, upload_session_id, part_number
        )
    }


@router.post(
    "/multipart/{upload_session_id}/complete", response_model=ApiResponse[FileMetadata]
)
async def complete_multipart(
    upload_session_id: uuid.UUID,
    data: MultipartComplete,
    response: Response,
    actor: FileActor = Depends(get_file_actor),
    service: FileService = Depends(get_file_service),
):
    private_response(response)
    return {
        "data": await service.complete_upload(actor, upload_session_id, multipart=data)
    }


@router.post(
    "/multipart/{upload_session_id}/abort", response_model=ApiResponse[FileMetadata]
)
async def abort_multipart(
    upload_session_id: uuid.UUID,
    response: Response,
    actor: FileActor = Depends(get_file_actor),
    service: FileService = Depends(get_file_service),
):
    private_response(response)
    return {"data": await service.abort_multipart_upload(actor, upload_session_id)}


@router.get("/{file_id}", response_model=ApiResponse[FileMetadata])
async def get_file(
    file_id: uuid.UUID,
    response: Response,
    actor: FileActor = Depends(get_file_actor),
    service: FileService = Depends(get_file_service),
):
    private_response(response)
    return {"data": await service.get_file_metadata(actor, file_id)}


@router.post("/{file_id}/download-url", response_model=ApiResponse[DownloadResponse])
async def download_url(
    file_id: uuid.UUID,
    response: Response,
    actor: FileActor = Depends(get_file_actor),
    service: FileService = Depends(get_file_service),
):
    private_response(response)
    return {"data": await service.create_download_url(actor, file_id)}


@router.delete("/{file_id}", response_model=ApiResponse[FileMetadata])
async def soft_delete(
    file_id: uuid.UUID,
    response: Response,
    actor: FileActor = Depends(get_file_actor),
    service: FileService = Depends(get_file_service),
):
    private_response(response)
    return {"data": await service.soft_delete_file(actor, file_id)}


@router.post("/{file_id}/purge", response_model=ApiResponse[FileMetadata])
async def purge_file(
    file_id: uuid.UUID,
    response: Response,
    actor: FileActor = Depends(require_file_permission("files.manage")),
    service: FileService = Depends(get_file_service),
):
    private_response(response)
    return {"data": await service.purge_file(actor, file_id)}
