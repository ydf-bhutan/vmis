import uuid
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query

from app.modules.badge_rules.repositories.badge_rules import list_rules
from app.modules.badge_rules.schemas.badge_rule import (
    AwardMethod,
    BadgeRuleCreate,
    BadgeRuleRead,
    BadgeRuleStatus,
    BadgeRuleUpdate,
    Measurement,
    Recipient,
)
from app.modules.badge_rules.services import badge_rules as service
from app.modules.files.policies.access import FileActor
from app.modules.files.routers.dependencies import (
    get_file_service,
    require_any_file_permission,
    require_file_permission,
)
from app.modules.files.schemas.file import DownloadResponse
from app.modules.files.services.files import FileService
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    pagination_params,
)

router = APIRouter(prefix="/api/v1/badge-rules", tags=["badge and milestone rules"])


@router.get("/options", response_model=ApiResponse[dict])
async def options(
    actor: FileActor = Depends(
        require_any_file_permission(
            "badge_rules.read", "badge_rules.create", "badge_rules.update"
        )
    ),
    files: FileService = Depends(get_file_service),
):
    if not actor.permissions & {
        "badge_rules.read",
        "badge_rules.create",
        "badge_rules.update",
    }:
        raise HTTPException(403, "Badge rule management permission is required")
    return ApiResponse(
        data={
            "eligible_user_types": [
                {"value": "VOLUNTEER", "label": "Volunteer"},
                {"value": "COORDINATOR", "label": "Coordinator"},
                {"value": "BOTH", "label": "Volunteer and coordinator"},
            ],
            "measurement_types": [
                {
                    "value": "VERIFIED_VOLUNTEER_HOURS",
                    "label": "Verified Service Hours",
                    "unit": "hours",
                },
                {
                    "value": "COORDINATOR_SERVICE_YEARS",
                    "label": "Coordinator Service",
                    "unit": "years",
                },
                {
                    "value": "VERIFIED_ACHIEVEMENT",
                    "label": "Verified Achievement",
                    "unit": None,
                },
            ],
            "award_methods": [
                {"value": "AUTOMATIC", "label": "Automatic"},
                {"value": "MANUAL", "label": "Manual"},
            ],
            "artwork": {
                "purpose": "BADGE_ARTWORK",
                "max_size_bytes": files.policies.get("BADGE_ARTWORK").max_size_bytes,
                "mime_types": list(files.policies.get("BADGE_ARTWORK").extensions),
            },
        },
        message="Badge rule options retrieved",
    )


@router.get("", response_model=PaginatedApiResponse[BadgeRuleRead])
async def list_catalog(
    actor: FileActor = Depends(require_file_permission("badge_rules.read")),
    files: FileService = Depends(get_file_service),
    pagination: PaginationParams = Depends(pagination_params),
    search: str | None = Query(None, max_length=255),
    is_active: bool | None = None,
    eligible_user_type: Recipient | None = None,
    measurement_type: Measurement | None = None,
    award_method: AwardMethod | None = None,
    sort_by: Literal[
        "name",
        "created_at",
        "status",
        "threshold_value",
        "effective_at",
        "display_order",
    ] = "name",
    sort_order: Literal["asc", "desc"] = "asc",
):
    actor.require("badge_rules.read")
    rows, meta = await list_rules(
        files.db,
        pagination,
        search,
        is_active,
        eligible_user_type,
        measurement_type,
        award_method,
        sort_by,
        sort_order,
    )
    return PaginatedApiResponse[BadgeRuleRead](
        message="Badge rules retrieved",
        data=[service.read(row) for row in rows],
        meta=meta,
    )


@router.get("/{rule_id}", response_model=ApiResponse[BadgeRuleRead])
async def get_record(
    rule_id: uuid.UUID,
    actor: FileActor = Depends(require_file_permission("badge_rules.read")),
    files: FileService = Depends(get_file_service),
):
    actor.require("badge_rules.read")
    return ApiResponse(
        data=service.read(await service.retrieve(files.db, rule_id)),
        message="Badge rule retrieved",
    )


@router.post("", response_model=ApiResponse[BadgeRuleRead], status_code=201)
async def create_record(
    data: BadgeRuleCreate,
    actor: FileActor = Depends(require_file_permission("badge_rules.create")),
    files: FileService = Depends(get_file_service),
):
    return ApiResponse(
        data=await service.create(files, actor, data), message="Badge rule created"
    )


@router.put("/{rule_id}", response_model=ApiResponse[BadgeRuleRead])
async def update_record(
    rule_id: uuid.UUID,
    data: BadgeRuleUpdate,
    actor: FileActor = Depends(require_file_permission("badge_rules.update")),
    files: FileService = Depends(get_file_service),
):
    return ApiResponse(
        data=await service.update(files, actor, rule_id, data),
        message="Badge rule updated",
    )


@router.patch("/{rule_id}/status", response_model=ApiResponse[BadgeRuleRead])
async def change_status(
    rule_id: uuid.UUID,
    data: BadgeRuleStatus,
    actor: FileActor = Depends(require_file_permission("badge_rules.deactivate")),
    files: FileService = Depends(get_file_service),
):
    return ApiResponse(
        data=await service.status(files, actor, rule_id, data.is_active),
        message="Badge rule status updated",
    )


@router.delete("/{rule_id}", response_model=ApiResponse[None])
async def delete_record(
    rule_id: uuid.UUID,
    actor: FileActor = Depends(require_file_permission("badge_rules.delete")),
    files: FileService = Depends(get_file_service),
):
    await service.delete(files, actor, rule_id)
    return ApiResponse(data=None, message="Badge rule deleted")


@router.get(
    "/{rule_id}/artwork-url", response_model=ApiResponse[DownloadResponse | None]
)
async def get_artwork(
    rule_id: uuid.UUID,
    actor: FileActor = Depends(require_file_permission("badge_rules.read")),
    files: FileService = Depends(get_file_service),
):
    return ApiResponse(
        data=await service.artwork_url(files, actor, rule_id),
        message="Badge artwork access retrieved",
    )
