"""Manage the documents and articles Vimo answers from."""

import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query, Response

from app.modules.files.policies.access import FileActor
from app.modules.files.routers.dependencies import (
    get_file_service,
    require_file_permission,
)
from app.modules.files.schemas.file import DownloadResponse
from app.modules.files.services.files import FileService
from app.modules.knowledge.constants import Category, Kind, ListFilter
from app.modules.knowledge.repositories import documents as repo
from app.modules.knowledge.schemas.document import (
    CorrectionCreate,
    DocumentCreate,
    DocumentRead,
    DocumentSummary,
    DocumentUpdate,
    KnowledgeOptions,
    PublishInput,
    SectionRead,
    VersionCreate,
    VersionText,
)
from app.modules.knowledge.services import documents, reading, versions
from app.modules.knowledge.services.common import retrieve
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    pagination_params,
)

router = APIRouter(prefix="/documents")
reader = require_file_permission("knowledge.read")
manager = require_file_permission("knowledge.manage")


@router.get("/options", response_model=ApiResponse[KnowledgeOptions])
async def get_options(
    actor: FileActor = Depends(reader), files: FileService = Depends(get_file_service)
):
    return ApiResponse(data=await reading.options(files))


@router.get("", response_model=PaginatedApiResponse[DocumentSummary])
async def list_documents(
    pagination: PaginationParams = Depends(pagination_params),
    search: str | None = Query(None, max_length=200),
    status: ListFilter | None = None,
    category: Category | None = None,
    kind: Kind | None = None,
    sort_by: Literal["title", "updated_at", "review_date"] = "updated_at",
    sort_order: Literal["asc", "desc"] = "desc",
    actor: FileActor = Depends(reader),
    files: FileService = Depends(get_file_service),
):
    rows, meta = await repo.list_documents(
        files.db,
        pagination,
        search=search,
        status=status,
        category=category,
        kind=kind,
        sort_by=sort_by,
        descending=sort_order == "desc",
    )
    return PaginatedApiResponse(data=await reading.summaries(files.db, rows), meta=meta)


@router.get("/summary", response_model=ApiResponse[dict[str, int]])
async def get_summary(
    actor: FileActor = Depends(reader), files: FileService = Depends(get_file_service)
):
    return ApiResponse(data=await repo.document_counts(files.db))


@router.post("", status_code=201, response_model=ApiResponse[DocumentRead])
async def create_document(
    data: DocumentCreate,
    actor: FileActor = Depends(manager),
    files: FileService = Depends(get_file_service),
):
    document_id = await documents.create(files, actor, data)
    return ApiResponse(data=await reading.read(files.db, document_id))


@router.get("/{document_id}", response_model=ApiResponse[DocumentRead])
async def get_document(
    document_id: uuid.UUID,
    actor: FileActor = Depends(reader),
    files: FileService = Depends(get_file_service),
):
    return ApiResponse(data=await reading.read(files.db, document_id))


@router.put("/{document_id}", response_model=ApiResponse[DocumentRead])
async def update_document(
    document_id: uuid.UUID,
    data: DocumentUpdate,
    actor: FileActor = Depends(manager),
    files: FileService = Depends(get_file_service),
):
    await documents.update(files.db, actor, document_id, data)
    return ApiResponse(data=await reading.read(files.db, document_id))


@router.delete("/{document_id}", status_code=204)
async def delete_document(
    document_id: uuid.UUID,
    actor: FileActor = Depends(manager),
    files: FileService = Depends(get_file_service),
):
    await documents.remove(files, actor, document_id)
    return Response(status_code=204)


@router.post(
    "/{document_id}/versions", status_code=201, response_model=ApiResponse[DocumentRead]
)
async def add_document_version(
    document_id: uuid.UUID,
    data: VersionCreate,
    actor: FileActor = Depends(manager),
    files: FileService = Depends(get_file_service),
):
    await documents.replace(files, actor, document_id, data)
    return ApiResponse(data=await reading.read(files.db, document_id))


@router.post("/{document_id}/publish", response_model=ApiResponse[DocumentRead])
async def publish_document(
    document_id: uuid.UUID,
    data: PublishInput,
    actor: FileActor = Depends(manager),
    files: FileService = Depends(get_file_service),
):
    await documents.publish(files.db, actor, document_id, data.version_id)
    return ApiResponse(data=await reading.read(files.db, document_id))


@router.post("/{document_id}/archive", response_model=ApiResponse[DocumentRead])
async def archive_document(
    document_id: uuid.UUID,
    actor: FileActor = Depends(manager),
    files: FileService = Depends(get_file_service),
):
    await documents.archive(files.db, actor, document_id)
    return ApiResponse(data=await reading.read(files.db, document_id))


@router.post("/{document_id}/restore", response_model=ApiResponse[DocumentRead])
async def restore_document(
    document_id: uuid.UUID,
    actor: FileActor = Depends(manager),
    files: FileService = Depends(get_file_service),
):
    await documents.restore(files.db, actor, document_id)
    return ApiResponse(data=await reading.read(files.db, document_id))


@router.get(
    "/{document_id}/versions/{version_id}/sections",
    response_model=PaginatedApiResponse[SectionRead],
)
async def list_sections(
    document_id: uuid.UUID,
    version_id: uuid.UUID,
    pagination: PaginationParams = Depends(pagination_params),
    actor: FileActor = Depends(reader),
    files: FileService = Depends(get_file_service),
):
    row = await retrieve(files.db, document_id)
    version = await versions.retrieve_version(files.db, row.id, version_id)
    rows, meta = await repo.sections(files.db, version.id, pagination)
    return PaginatedApiResponse(
        data=[SectionRead.model_validate(item, from_attributes=True) for item in rows],
        meta=meta,
    )


@router.get(
    "/{document_id}/versions/{version_id}/text",
    response_model=ApiResponse[VersionText],
)
async def get_text(
    document_id: uuid.UUID,
    version_id: uuid.UUID,
    actor: FileActor = Depends(reader),
    files: FileService = Depends(get_file_service),
):
    content = await versions.editable_text(files.db, document_id, version_id)
    return ApiResponse(data=VersionText(version_id=version_id, content=content))


@router.post(
    "/{document_id}/versions/{version_id}/text",
    status_code=201,
    response_model=ApiResponse[DocumentRead],
)
async def correct_text(
    document_id: uuid.UUID,
    version_id: uuid.UUID,
    data: CorrectionCreate,
    actor: FileActor = Depends(manager),
    files: FileService = Depends(get_file_service),
):
    await documents.correct(files, actor, document_id, version_id, data)
    return ApiResponse(data=await reading.read(files.db, document_id))


@router.get(
    "/{document_id}/versions/{version_id}/download",
    response_model=ApiResponse[DownloadResponse],
)
async def download_version(
    document_id: uuid.UUID,
    version_id: uuid.UUID,
    actor: FileActor = Depends(reader),
    files: FileService = Depends(get_file_service),
):
    return ApiResponse(
        data=await versions.download(files, actor, document_id, version_id)
    )


@router.post(
    "/{document_id}/versions/{version_id}/retry",
    response_model=ApiResponse[DocumentRead],
)
async def retry_version(
    document_id: uuid.UUID,
    version_id: uuid.UUID,
    actor: FileActor = Depends(manager),
    files: FileService = Depends(get_file_service),
):
    await versions.retry(files.db, actor, document_id, version_id)
    return ApiResponse(data=await reading.read(files.db, document_id))
