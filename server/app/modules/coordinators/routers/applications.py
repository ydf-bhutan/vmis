import uuid
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import AwareDatetime
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.db.session import get_db
from app.modules.coordinators.models import CoordinatorApplication
from app.modules.coordinators.repositories import applications as repo
from app.modules.coordinators.schemas.application import (
    CoordinatorApplicationCreate,
    CoordinatorApplicationResponse,
    CoordinatorApplicationSummary,
    CoordinatorApplicationUpdate,
    CoordinatorPseaReview,
    CoordinatorPseaSubmission,
    PseaStatus,
)
from app.modules.coordinators.services import applications as service
from app.modules.files.routers.dependencies import get_file_service
from app.modules.files.schemas.file import DownloadResponse
from app.modules.files.services import FileService
from app.modules.onboarding.services.common import (
    WorkflowActor,
    found,
    get_actor,
    require_actor_permission,
    require_any_actor_permission,
    require_submission_owner,
)
from app.modules.onboarding.services.review_policy import (
    get_programme_settings as get_settings,
)
from app.modules.organizations.repositories import organizations as org_repo
from app.modules.users.services.related import with_related
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    pagination_params,
)
from app.shared.api_documentation import operation_description
from app.shared.workflow_schemas import RequiredReview, Review

router = APIRouter(prefix="/api/v1", tags=["coordinator applications"])


@router.post(
    "/coordinator-applications",
    status_code=201,
    response_model=ApiResponse[CoordinatorApplicationResponse],
    description=operation_description("/api/v1/coordinator-applications", "POST"),
)
async def submit(
    data: CoordinatorApplicationCreate,
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
    files: FileService = Depends(get_file_service),
):
    return {
        "data": await service.detail(
            db, await service.submit(db, actor, settings, data, files)
        )
    }


@router.get(
    "/me/coordinator-applications",
    response_model=PaginatedApiResponse[CoordinatorApplicationSummary],
    summary="GET me/coordinator-applications",
    description=operation_description("/api/v1/me/coordinator-applications", "GET"),
)
async def own(
    status: Literal[
        "DRAFT", "PENDING", "REVISION_REQUIRED", "APPROVED", "REJECTED", "CANCELLED"
    ]
    | None = None,
    application_type: Literal["ORGANIZATION", "ADMINISTRATIVE_AREA"] | None = None,
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
):
    rows, meta = await repo.own_application_summaries(
        db,
        pagination,
        applicant_user_id=actor.user_id,
        status=status,
        application_type=application_type,
    )
    return {"data": rows, "meta": meta}


@router.get(
    "/me/coordinator-applications/{application_id}",
    response_model=ApiResponse[CoordinatorApplicationResponse],
    summary="GET me/coordinator-applications/{application_id}",
    description=operation_description(
        "/api/v1/me/coordinator-applications/{application_id}", "GET"
    ),
)
async def detail(
    application_id: uuid.UUID,
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
):
    return {
        "data": await service.detail(db, await service.owned(db, actor, application_id))
    }


@router.patch(
    "/me/coordinator-applications/{application_id}",
    response_model=ApiResponse[CoordinatorApplicationResponse],
    summary="PATCH me/coordinator-applications/{application_id}",
    description=operation_description(
        "/api/v1/me/coordinator-applications/{application_id}", "PATCH"
    ),
)
async def edit(
    application_id: uuid.UUID,
    data: CoordinatorApplicationUpdate,
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
    files: FileService = Depends(get_file_service),
):
    return {
        "data": await service.detail(
            db, await service.edit(db, actor, settings, application_id, data, files)
        )
    }


@router.post(
    "/me/coordinator-applications/{application_id}/resubmit",
    response_model=ApiResponse[CoordinatorApplicationResponse],
    summary="POST me/coordinator-applications/{application_id}/resubmit",
    description=operation_description(
        "/api/v1/me/coordinator-applications/{application_id}/resubmit", "POST"
    ),
)
async def resubmit(
    application_id: uuid.UUID,
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
):
    return {
        "data": await service.detail(
            db, await service.owner_action(db, actor, application_id, "RESUBMITTED")
        )
    }


@router.post(
    "/me/coordinator-applications/{application_id}/cancel",
    response_model=ApiResponse[CoordinatorApplicationResponse],
    summary="POST me/coordinator-applications/{application_id}/cancel",
    description=operation_description(
        "/api/v1/me/coordinator-applications/{application_id}/cancel", "POST"
    ),
)
async def cancel(
    application_id: uuid.UUID,
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
):
    return {
        "data": await service.detail(
            db, await service.owner_action(db, actor, application_id, "CANCELLED")
        )
    }


@router.get(
    "/admin/coordinator-applications",
    response_model=PaginatedApiResponse[CoordinatorApplicationResponse],
    summary="GET admin/coordinator-applications",
    description=operation_description("/api/v1/admin/coordinator-applications", "GET"),
)
async def admin_list(
    status: Literal["PENDING", "APPROVED", "REJECTED", "REVISION_REQUIRED", "CANCELLED"]
    | None = None,
    review_status: Literal[
        "PENDING",
        "APPROVED",
        "REJECTED",
        "REVISION_REQUIRED",
        "CANCELLED",
    ]
    | None = None,
    psea_status: PseaStatus | None = None,
    application_type: Literal["ORGANIZATION", "ADMINISTRATIVE_AREA"] | None = None,
    organization_id: uuid.UUID | None = None,
    administrative_area_id: uuid.UUID | None = None,
    applicant_user_id: uuid.UUID | None = None,
    submitted_from: AwareDatetime | None = None,
    submitted_to: AwareDatetime | None = None,
    search: str | None = Query(None, max_length=255),
    actor: WorkflowActor = Depends(
        require_actor_permission("coordinators.applications.read_all")
    ),
    db: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
):
    actor.require("coordinators.applications.read_all")
    rows, meta = await repo.applications(
        db,
        pagination,
        status=status,
        review_status=review_status,
        psea_status=psea_status,
        application_type=application_type,
        organization_id=organization_id,
        administrative_area_id=administrative_area_id,
        applicant_user_id=applicant_user_id,
        submitted_from=submitted_from,
        submitted_to=submitted_to,
        search=search,
    )
    return {
        "data": await with_related(db, CoordinatorApplicationResponse, rows),
        "meta": meta,
    }


@router.get(
    "/admin/coordinator-applications/summary",
    response_model=ApiResponse[dict[str, int]],
    summary="GET admin/coordinator-applications/summary",
    description=operation_description(
        "/api/v1/admin/coordinator-applications/summary", "GET"
    ),
)
async def admin_summary(
    actor: WorkflowActor = Depends(
        require_actor_permission("coordinators.applications.read_all")
    ),
    db: AsyncSession = Depends(get_db),
):
    actor.require("coordinators.applications.read_all")
    return {"data": await repo.application_counts(db)}


@router.get(
    "/admin/coordinator-applications/{application_id}",
    response_model=ApiResponse[CoordinatorApplicationResponse],
    summary="GET admin/coordinator-applications/{application_id}",
    description=operation_description(
        "/api/v1/admin/coordinator-applications/{application_id}", "GET"
    ),
)
async def admin_detail(
    application_id: uuid.UUID,
    actor: WorkflowActor = Depends(
        require_actor_permission("coordinators.applications.read_all")
    ),
    db: AsyncSession = Depends(get_db),
):
    actor.require("coordinators.applications.read_all")
    row = found(
        await org_repo.get(db, CoordinatorApplication, application_id),
        "Coordinator application",
    )
    await require_submission_owner(db, row.applicant_user_id, "Coordinator application")
    [data] = await with_related(
        db, CoordinatorApplicationResponse, [await service.detail(db, row)]
    )
    return {"data": data}


@router.post(
    "/admin/coordinator-applications/{application_id}/approve",
    response_model=ApiResponse[CoordinatorApplicationResponse],
    summary="POST admin/coordinator-applications/{application_id}/approve",
    description=operation_description(
        "/api/v1/admin/coordinator-applications/{application_id}/approve", "POST"
    ),
)
async def approve(
    application_id: uuid.UUID,
    data: Review,
    actor: WorkflowActor = Depends(
        require_actor_permission("coordinators.applications.approve")
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    return {
        "data": await service.detail(
            db,
            await service.review(
                db, actor, settings, application_id, "APPROVED", data.comment
            ),
        )
    }


@router.post(
    "/admin/coordinator-applications/{application_id}/request-revision",
    response_model=ApiResponse[CoordinatorApplicationResponse],
    summary="POST admin/coordinator-applications/{application_id}/request-revision",
    description=operation_description(
        "/api/v1/admin/coordinator-applications/{application_id}/request-revision",
        "POST",
    ),
)
async def revise(
    application_id: uuid.UUID,
    data: RequiredReview,
    actor: WorkflowActor = Depends(
        require_actor_permission("coordinators.applications.request_revision")
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    return {
        "data": await service.detail(
            db,
            await service.review(
                db, actor, settings, application_id, "REVISION_REQUIRED", data.comment
            ),
        )
    }


@router.post(
    "/admin/coordinator-applications/{application_id}/reject",
    response_model=ApiResponse[CoordinatorApplicationResponse],
    summary="POST admin/coordinator-applications/{application_id}/reject",
    description=operation_description(
        "/api/v1/admin/coordinator-applications/{application_id}/reject", "POST"
    ),
)
async def reject(
    application_id: uuid.UUID,
    data: RequiredReview,
    actor: WorkflowActor = Depends(
        require_actor_permission("coordinators.applications.reject")
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    return {
        "data": await service.detail(
            db,
            await service.review(
                db, actor, settings, application_id, "REJECTED", data.comment
            ),
        )
    }


@router.post(
    "/admin/coordinator-applications/{application_id}/psea-certificate/{action}",
    response_model=ApiResponse[CoordinatorApplicationResponse],
    dependencies=[
        Depends(require_actor_permission("coordinators.applications.read_all"))
    ],
)
async def review_psea(
    application_id: uuid.UUID,
    action: Literal["approve", "request-revision", "reject"],
    data: CoordinatorPseaReview,
    actor: WorkflowActor = Depends(
        require_any_actor_permission(
            "coordinators.applications.approve",
            "coordinators.applications.request_revision",
            "coordinators.applications.reject",
        )
    ),
    db: AsyncSession = Depends(get_db),
):
    target = {
        "approve": "APPROVED",
        "request-revision": "REVISION_REQUIRED",
        "reject": "REJECTED",
    }[action]
    row = await service.review_psea(
        db, actor, application_id, target, data.version, data.comment
    )
    return {"data": await service.detail(db, row)}


@router.put(
    "/me/coordinator-applications/{application_id}/psea-certificate",
    response_model=ApiResponse[CoordinatorApplicationResponse],
    description="Attach a private PSEA certificate to your approved coordinator application.",
)
async def submit_psea(
    application_id: uuid.UUID,
    data: CoordinatorPseaSubmission,
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
    files: FileService = Depends(get_file_service),
):
    return {
        "data": await service.detail(
            db,
            await service.submit_psea(
                db, actor, application_id, data.psea_certificate_file_id, files
            ),
        )
    }


@router.get(
    "/coordinator-applications/{application_id}/supporting-document-url",
    response_model=ApiResponse[DownloadResponse],
    summary="GET coordinator-applications/{application_id}/supporting-document-url",
    description=operation_description(
        "/api/v1/coordinator-applications/{application_id}/supporting-document-url",
        "GET",
    ),
)
async def document(
    application_id: uuid.UUID,
    document_kind: Literal["supporting", "psea"] = "supporting",
    preview: bool = False,
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
    files: FileService = Depends(get_file_service),
):
    row = found(
        await org_repo.get(db, CoordinatorApplication, application_id),
        "Coordinator application",
    )
    if row.applicant_user_id != actor.user_id:
        actor.require("coordinators.applications.read_all")
    await require_submission_owner(db, row.applicant_user_id, "Coordinator application")
    file_id = (
        row.psea_certificate_file_id
        if document_kind == "psea"
        else row.supporting_file_id
    )
    if file_id is None:
        raise HTTPException(404, "No supporting document")

    async def allowed(file):
        return file.id == file_id

    return {
        "data": await files.create_domain_download_url(
            file_id, actor=actor, authorize=allowed, preview=preview
        )
    }
