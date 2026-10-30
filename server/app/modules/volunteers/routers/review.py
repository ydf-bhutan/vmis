import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query
from pydantic import AwareDatetime
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.modules.coordinators.services.scope import consent_scope
from app.modules.files.routers.dependencies import get_file_service
from app.modules.files.schemas import DownloadResponse
from app.modules.files.services import FileService
from app.modules.onboarding.documentation import operation_description
from app.modules.onboarding.services.common import (
    WorkflowActor,
    require_actor_permission,
    require_any_actor_permission,
)
from app.modules.volunteers import repositories as repo
from app.modules.volunteers.schemas import ConsentResponse, ConsentSummary
from app.modules.volunteers.services import consents
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    pagination_params,
)
from app.shared.workflow_schemas import RequiredReview, Review

router = APIRouter(prefix="/api/v1", tags=["Volunteer consent review"])


@router.get(
    "/coordinator/volunteer-consents",
    response_model=PaginatedApiResponse[ConsentSummary],
    summary="GET coordinator/volunteer-consents",
    description=operation_description("/api/v1/coordinator/volunteer-consents", "GET"),
)
@router.get(
    "/admin/volunteer-consents",
    response_model=PaginatedApiResponse[ConsentSummary],
    summary="GET admin/volunteer-consents",
    description=operation_description("/api/v1/admin/volunteer-consents", "GET"),
)
async def list_consents(
    status: Literal["PENDING", "VERIFIED", "REJECTED", "REVISION_REQUIRED"]
    | None = None,
    organization_id: uuid.UUID | None = None,
    submitted_from: AwareDatetime | None = None,
    submitted_to: AwareDatetime | None = None,
    volunteer_search: str | None = Query(None, max_length=150),
    actor: WorkflowActor = Depends(
        require_any_actor_permission(
            "volunteers.consents.read_all", "volunteers.consents.read_scoped"
        )
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
    pagination: PaginationParams = Depends(pagination_params),
):
    actor.require(
        "volunteers.consents.read_all"
        if "volunteers.consents.read_all" in actor.permissions
        else "volunteers.consents.read_scoped"
    )
    rows, meta = await repo.consents(
        db,
        pagination,
        scope=consent_scope(actor, settings),
        status=status,
        organization_id=organization_id,
        submitted_from=submitted_from,
        submitted_to=submitted_to,
        volunteer_search=volunteer_search,
    )
    return {"data": rows, "meta": meta}


@router.get(
    "/coordinator/volunteer-consents/{consent_id}",
    response_model=ApiResponse[ConsentResponse],
    summary="GET coordinator/volunteer-consents/{consent_id}",
    description=operation_description(
        "/api/v1/coordinator/volunteer-consents/{consent_id}", "GET"
    ),
)
@router.get(
    "/admin/volunteer-consents/{consent_id}",
    response_model=ApiResponse[ConsentResponse],
    summary="GET admin/volunteer-consents/{consent_id}",
    description=operation_description(
        "/api/v1/admin/volunteer-consents/{consent_id}", "GET"
    ),
)
async def detail(
    consent_id: uuid.UUID,
    actor: WorkflowActor = Depends(
        require_any_actor_permission(
            "volunteers.consents.read_all", "volunteers.consents.read_scoped"
        )
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    return {
        "data": await consents.detail(
            db, await consents.reviewer_detail(db, actor, settings, consent_id)
        )
    }


@router.post(
    "/coordinator/volunteer-consents/{consent_id}/verify",
    response_model=ApiResponse[ConsentResponse],
    summary="POST coordinator/volunteer-consents/{consent_id}/verify",
    description=operation_description(
        "/api/v1/coordinator/volunteer-consents/{consent_id}/verify", "POST"
    ),
)
@router.post(
    "/admin/volunteer-consents/{consent_id}/verify",
    response_model=ApiResponse[ConsentResponse],
    summary="POST admin/volunteer-consents/{consent_id}/verify",
    description=operation_description(
        "/api/v1/admin/volunteer-consents/{consent_id}/verify", "POST"
    ),
)
async def verify(
    consent_id: uuid.UUID,
    data: Review,
    actor: WorkflowActor = Depends(
        require_actor_permission("volunteers.consents.verify")
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    return {
        "data": await consents.detail(
            db,
            await consents.review(
                db, actor, settings, consent_id, "VERIFIED", data.comment
            ),
        )
    }


@router.post(
    "/coordinator/volunteer-consents/{consent_id}/request-revision",
    response_model=ApiResponse[ConsentResponse],
    summary="POST coordinator/volunteer-consents/{consent_id}/request-revision",
    description=operation_description(
        "/api/v1/coordinator/volunteer-consents/{consent_id}/request-revision", "POST"
    ),
)
@router.post(
    "/admin/volunteer-consents/{consent_id}/request-revision",
    response_model=ApiResponse[ConsentResponse],
    summary="POST admin/volunteer-consents/{consent_id}/request-revision",
    description=operation_description(
        "/api/v1/admin/volunteer-consents/{consent_id}/request-revision", "POST"
    ),
)
async def revise(
    consent_id: uuid.UUID,
    data: RequiredReview,
    actor: WorkflowActor = Depends(
        require_actor_permission("volunteers.consents.request_revision")
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    return {
        "data": await consents.detail(
            db,
            await consents.review(
                db, actor, settings, consent_id, "REVISION_REQUIRED", data.comment
            ),
        )
    }


@router.post(
    "/coordinator/volunteer-consents/{consent_id}/reject",
    response_model=ApiResponse[ConsentResponse],
    summary="POST coordinator/volunteer-consents/{consent_id}/reject",
    description=operation_description(
        "/api/v1/coordinator/volunteer-consents/{consent_id}/reject", "POST"
    ),
)
@router.post(
    "/admin/volunteer-consents/{consent_id}/reject",
    response_model=ApiResponse[ConsentResponse],
    summary="POST admin/volunteer-consents/{consent_id}/reject",
    description=operation_description(
        "/api/v1/admin/volunteer-consents/{consent_id}/reject", "POST"
    ),
)
async def reject(
    consent_id: uuid.UUID,
    data: RequiredReview,
    actor: WorkflowActor = Depends(
        require_actor_permission("volunteers.consents.reject")
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    return {
        "data": await consents.detail(
            db,
            await consents.review(
                db, actor, settings, consent_id, "REJECTED", data.comment
            ),
        )
    }


@router.get(
    "/coordinator/volunteer-consents/{consent_id}/document-url",
    response_model=ApiResponse[DownloadResponse],
    summary="GET coordinator/volunteer-consents/{consent_id}/document-url",
    description=operation_description(
        "/api/v1/coordinator/volunteer-consents/{consent_id}/document-url", "GET"
    ),
)
@router.get(
    "/admin/volunteer-consents/{consent_id}/document-url",
    response_model=ApiResponse[DownloadResponse],
    summary="GET admin/volunteer-consents/{consent_id}/document-url",
    description=operation_description(
        "/api/v1/admin/volunteer-consents/{consent_id}/document-url", "GET"
    ),
)
async def document(
    consent_id: uuid.UUID,
    actor: WorkflowActor = Depends(
        require_any_actor_permission(
            "volunteers.consents.read_all", "volunteers.consents.read_scoped"
        )
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
    files: FileService = Depends(get_file_service),
):
    row = await consents.reviewer_detail(db, actor, settings, consent_id)

    async def allowed(file):
        return file.id == row.document_file_id

    return {
        "data": await files.create_domain_download_url(
            row.document_file_id, actor=actor, authorize=allowed
        )
    }
