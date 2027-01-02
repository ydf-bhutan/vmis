import uuid
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import AwareDatetime
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.db.session import get_db
from app.modules.coordinators.services.scope import area_descendants
from app.modules.files.routers.dependencies import get_file_service
from app.modules.files.schemas.file import DownloadResponse
from app.modules.files.services import FileService
from app.modules.onboarding.services.common import (
    WorkflowActor,
    found,
    get_actor,
    require_actor_permission,
    require_any_actor_permission,
)
from app.modules.onboarding.services.review_policy import get_programme_settings
from app.modules.organizations.models import OrganizationRegistrationRequest
from app.modules.organizations.repositories import organizations as repo
from app.modules.organizations.schemas.registration import (
    OrganizationRequestApprove,
    OrganizationRequestCreate,
    OrganizationRequestResponse,
    OrganizationRequestUpdate,
)
from app.modules.organizations.services import registration as service
from app.modules.users.services.related import with_related
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    pagination_params,
)
from app.shared.api_documentation import operation_description
from app.shared.workflow_schemas import RequiredReview

router = APIRouter(prefix="/api/v1", tags=["organization registration requests"])


@router.post(
    "/organization-registration-requests",
    status_code=201,
    response_model=ApiResponse[OrganizationRequestResponse],
    summary="POST organization-registration-requests",
    description=operation_description(
        "/api/v1/organization-registration-requests", "POST"
    ),
)
async def submit(
    data: OrganizationRequestCreate,
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
    files: FileService = Depends(get_file_service),
):
    return {
        "data": await service.detail(db, await service.submit(db, actor, data, files))
    }


@router.get(
    "/me/organization-registration-requests",
    response_model=PaginatedApiResponse[OrganizationRequestResponse],
    summary="GET me/organization-registration-requests",
    description=operation_description(
        "/api/v1/me/organization-registration-requests", "GET"
    ),
)
async def my_requests(
    status: Literal["PENDING", "APPROVED", "REJECTED", "REVISION_REQUIRED", "CANCELLED"]
    | None = None,
    search: str | None = Query(None, max_length=255),
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
):
    actor.require("profile.read")
    rows, meta = await repo.requests_list(
        db,
        pagination,
        applicant_user_id=actor.user_id,
        status=status,
        search=search.strip() if search and search.strip() else None,
    )
    return {"data": rows, "meta": meta}


@router.get(
    "/me/organization-registration-requests/{request_id}",
    response_model=ApiResponse[OrganizationRequestResponse],
    summary="GET me/organization-registration-requests/{request_id}",
    description=operation_description(
        "/api/v1/me/organization-registration-requests/{request_id}", "GET"
    ),
)
async def my_request(
    request_id: uuid.UUID,
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
):
    return {
        "data": await service.detail(db, await service.owned(db, actor, request_id))
    }


@router.patch(
    "/me/organization-registration-requests/{request_id}",
    response_model=ApiResponse[OrganizationRequestResponse],
    summary="PATCH me/organization-registration-requests/{request_id}",
    description=operation_description(
        "/api/v1/me/organization-registration-requests/{request_id}", "PATCH"
    ),
)
async def edit(
    request_id: uuid.UUID,
    data: OrganizationRequestUpdate,
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
    files: FileService = Depends(get_file_service),
):
    return {
        "data": await service.detail(
            db, await service.edit(db, actor, request_id, data, files)
        )
    }


@router.post(
    "/me/organization-registration-requests/{request_id}/resubmit",
    response_model=ApiResponse[OrganizationRequestResponse],
    summary="POST me/organization-registration-requests/{request_id}/resubmit",
    description=operation_description(
        "/api/v1/me/organization-registration-requests/{request_id}/resubmit", "POST"
    ),
)
async def resubmit(
    request_id: uuid.UUID,
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
):
    return {
        "data": await service.detail(
            db, await service.owner_action(db, actor, request_id, "RESUBMITTED")
        )
    }


@router.post(
    "/me/organization-registration-requests/{request_id}/cancel",
    response_model=ApiResponse[OrganizationRequestResponse],
    summary="POST me/organization-registration-requests/{request_id}/cancel",
    description=operation_description(
        "/api/v1/me/organization-registration-requests/{request_id}/cancel", "POST"
    ),
)
async def cancel(
    request_id: uuid.UUID,
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
):
    return {
        "data": await service.detail(
            db, await service.owner_action(db, actor, request_id, "CANCELLED")
        )
    }


async def _review_locations(
    db: AsyncSession, actor: WorkflowActor, settings: Settings
) -> list[uuid.UUID] | None:
    """The places whose requests a person reviews; None means everywhere."""
    if "organizations.requests.read_all" in actor.permissions:
        return None
    actor.require("organizations.requests.read_scoped")
    if not settings.onboarding_area_can_review_organizations:
        raise HTTPException(403, "Administrative-area organization review is disabled")
    return list(
        (await db.scalars(area_descendants(actor.user_id, read_only=True))).all()
    )


@router.get(
    "/admin/organization-registration-requests/summary",
    response_model=ApiResponse[dict[str, int]],
    summary="GET admin/organization-registration-requests/summary",
    description=operation_description(
        "/api/v1/admin/organization-registration-requests/summary", "GET"
    ),
)
async def admin_request_summary(
    actor: WorkflowActor = Depends(
        require_any_actor_permission(
            "organizations.requests.read_all", "organizations.requests.read_scoped"
        )
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_programme_settings),
):
    locations = await _review_locations(db, actor, settings)
    return {"data": await repo.request_counts(db, locations)}


@router.get(
    "/admin/organization-registration-requests",
    response_model=PaginatedApiResponse[OrganizationRequestResponse],
    summary="GET admin/organization-registration-requests",
    description=operation_description(
        "/api/v1/admin/organization-registration-requests", "GET"
    ),
)
async def admin_requests(
    status: Literal["PENDING", "APPROVED", "REJECTED", "REVISION_REQUIRED", "CANCELLED"]
    | None = None,
    organization_type_id: uuid.UUID | None = None,
    location_id: uuid.UUID | None = None,
    applicant_user_id: uuid.UUID | None = None,
    submitted_from: AwareDatetime | None = None,
    submitted_to: AwareDatetime | None = None,
    search: str | None = Query(None, max_length=255),
    actor: WorkflowActor = Depends(
        require_any_actor_permission(
            "organizations.requests.read_all", "organizations.requests.read_scoped"
        )
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_programme_settings),
    pagination: PaginationParams = Depends(pagination_params),
):
    filters: dict[str, Any] = {
        "status": status,
        "organization_type_id": organization_type_id,
        "location_id": location_id,
        "applicant_user_id": applicant_user_id,
        "submitted_from": submitted_from,
        "submitted_to": submitted_to,
        "search": search,
    }
    locations = await _review_locations(db, actor, settings)
    rows, meta = await repo.requests_list(
        db, pagination, allowed_locations=locations, **filters
    )
    return {
        "data": await with_related(db, OrganizationRequestResponse, rows),
        "meta": meta,
    }


@router.get(
    "/admin/organization-registration-requests/{request_id}",
    response_model=ApiResponse[OrganizationRequestResponse],
    summary="GET admin/organization-registration-requests/{request_id}",
    description=operation_description(
        "/api/v1/admin/organization-registration-requests/{request_id}", "GET"
    ),
)
async def admin_request(
    request_id: uuid.UUID,
    actor: WorkflowActor = Depends(
        require_any_actor_permission(
            "organizations.requests.read_all", "organizations.requests.read_scoped"
        )
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_programme_settings),
):
    row = found(
        await repo.get(db, OrganizationRegistrationRequest, request_id),
        "Organization request",
    )
    code = (
        "organizations.requests.read_all"
        if "organizations.requests.read_all" in actor.permissions
        else "organizations.requests.read_scoped"
    )
    await service.review_scope(db, actor, settings, row, code)
    [data] = await with_related(
        db, OrganizationRequestResponse, [await service.detail(db, row)]
    )
    return {"data": data}


@router.post(
    "/admin/organization-registration-requests/{request_id}/approve",
    response_model=ApiResponse[OrganizationRequestResponse],
    summary="POST admin/organization-registration-requests/{request_id}/approve",
    description=operation_description(
        "/api/v1/admin/organization-registration-requests/{request_id}/approve", "POST"
    ),
)
async def approve(
    request_id: uuid.UUID,
    data: OrganizationRequestApprove,
    actor: WorkflowActor = Depends(
        require_actor_permission("organizations.requests.approve")
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_programme_settings),
):
    return {
        "data": await service.detail(
            db,
            await service.review(
                db, actor, settings, request_id, "APPROVED", data.comment, data
            ),
        )
    }


@router.post(
    "/admin/organization-registration-requests/{request_id}/request-revision",
    response_model=ApiResponse[OrganizationRequestResponse],
    summary="POST admin/organization-registration-requests/{request_id}/request-revision",
    description=operation_description(
        "/api/v1/admin/organization-registration-requests/{request_id}/request-revision",
        "POST",
    ),
)
async def revise(
    request_id: uuid.UUID,
    data: RequiredReview,
    actor: WorkflowActor = Depends(
        require_actor_permission("organizations.requests.request_revision")
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_programme_settings),
):
    return {
        "data": await service.detail(
            db,
            await service.review(
                db, actor, settings, request_id, "REVISION_REQUIRED", data.comment
            ),
        )
    }


@router.post(
    "/admin/organization-registration-requests/{request_id}/reject",
    response_model=ApiResponse[OrganizationRequestResponse],
    summary="POST admin/organization-registration-requests/{request_id}/reject",
    description=operation_description(
        "/api/v1/admin/organization-registration-requests/{request_id}/reject", "POST"
    ),
)
async def reject(
    request_id: uuid.UUID,
    data: RequiredReview,
    actor: WorkflowActor = Depends(
        require_actor_permission("organizations.requests.reject")
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_programme_settings),
):
    return {
        "data": await service.detail(
            db,
            await service.review(
                db, actor, settings, request_id, "REJECTED", data.comment
            ),
        )
    }


@router.get(
    "/organization-registration-requests/{request_id}/supporting-document-url",
    response_model=ApiResponse[DownloadResponse],
    summary="GET organization-registration-requests/{request_id}/supporting-document-url",
    description=operation_description(
        "/api/v1/organization-registration-requests/{request_id}/supporting-document-url",
        "GET",
    ),
)
async def document(
    request_id: uuid.UUID,
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_programme_settings),
    files: FileService = Depends(get_file_service),
):
    row = found(
        await repo.get(db, OrganizationRegistrationRequest, request_id),
        "Organization request",
    )
    if row.applicant_user_id != actor.user_id:
        code = (
            "organizations.requests.read_all"
            if "organizations.requests.read_all" in actor.permissions
            else "organizations.requests.read_scoped"
        )
        await service.review_scope(db, actor, settings, row, code)
    if row.supporting_file_id is None:
        raise HTTPException(404, "No supporting document")

    async def authorized(file):
        return file.id == row.supporting_file_id

    return {
        "data": await files.create_domain_download_url(
            row.supporting_file_id, actor=actor, authorize=authorized
        )
    }
