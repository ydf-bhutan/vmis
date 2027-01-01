"""Change the platform guides Vimo uses to explain VMIS."""

from fastapi import APIRouter, Depends, Query

from app.modules.files.policies.access import FileActor
from app.modules.files.routers.dependencies import (
    get_file_service,
    require_file_permission,
)
from app.modules.files.services.files import FileService
from app.modules.knowledge.schemas.guide import (
    GuideGroup,
    GuideRead,
    GuideRestore,
    GuideState,
    GuideSummary,
    GuideUpdate,
)
from app.modules.knowledge.services import guide_editing
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    pagination_params,
)

router = APIRouter(prefix="/guides")
reader = require_file_permission("knowledge.read")
manager = require_file_permission("knowledge.manage")


@router.get("", response_model=PaginatedApiResponse[GuideSummary])
async def list_guides(
    pagination: PaginationParams = Depends(pagination_params),
    search: str | None = Query(None, max_length=200),
    group: GuideGroup | None = None,
    state: GuideState | None = None,
    actor: FileActor = Depends(reader),
    files: FileService = Depends(get_file_service),
):
    rows, meta = await guide_editing.list_guides(
        files.db, pagination, search=search, group=group, state=state
    )
    return PaginatedApiResponse(data=rows, meta=meta)


@router.get("/{guide_id}", response_model=ApiResponse[GuideRead])
async def get_guide(
    guide_id: str,
    actor: FileActor = Depends(reader),
    files: FileService = Depends(get_file_service),
):
    return ApiResponse(data=await guide_editing.read_guide(files.db, guide_id))


@router.put("/{guide_id}", response_model=ApiResponse[GuideRead])
async def update_guide(
    guide_id: str,
    data: GuideUpdate,
    actor: FileActor = Depends(manager),
    files: FileService = Depends(get_file_service),
):
    await guide_editing.update_guide(files.db, actor, guide_id, data)
    return ApiResponse(data=await guide_editing.read_guide(files.db, guide_id))


@router.post("/{guide_id}/restore", response_model=ApiResponse[GuideRead])
async def restore_guide(
    guide_id: str,
    data: GuideRestore,
    actor: FileActor = Depends(manager),
    files: FileService = Depends(get_file_service),
):
    await guide_editing.restore_guide(files.db, actor, guide_id, data.revision)
    return ApiResponse(data=await guide_editing.read_guide(files.db, guide_id))
