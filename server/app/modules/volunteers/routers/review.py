import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query
from pydantic import AwareDatetime
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.db.session import get_db
from app.modules.coordinators.services.scope import consent_scope
from app.modules.files.routers.dependencies import get_file_service
from app.modules.files.schemas.file import DownloadResponse
from app.modules.files.services import FileService
from app.modules.onboarding.services.common import (
    WorkflowActor,
    require_actor_permission,
    require_any_actor_permission,
)
from app.modules.onboarding.services.review_policy import (
    get_programme_settings as get_settings,
)
from app.modules.users.services.avatars import avatar_download
from app.modules.users.services.related import with_related
from app.modules.volunteers.repositories import consents as repo
from app.modules.volunteers.schemas.consent import ConsentResponse, ConsentSummary
from app.modules.volunteers.services import consents
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    pagination_params,
)
from app.shared.api_documentation import operation_description
from app.shared.review_text import ConsentRichReview as RequiredReview
from app.shared.review_text import OptionalConsentRichReview as Review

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
    return {"data": await consents.summary_page(db, rows), "meta": meta}


@router.get(
    "/coordinator/volunteer-consents/summary",
    response_model=ApiResponse[dict[str, int]],
    summary="GET coordinator/volunteer-consents/summary",
    description=operation_description(
        "/api/v1/coordinator/volunteer-consents/summary", "GET"
    ),
)
@router.get(
    "/admin/volunteer-consents/summary",
    response_model=ApiResponse[dict[str, int]],
    summary="GET admin/volunteer-consents/summary",
    description=operation_description(
        "/api/v1/admin/volunteer-consents/summary", "GET"
    ),
)
async def consent_summary(
    actor: WorkflowActor = Depends(
        require_any_actor_permission(
            "volunteers.consents.read_all", "volunteers.consents.read_scoped"
        )
    ),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    actor.require(
        "volunteers.consents.read_all"
        if "volunteers.consents.read_all" in actor.permissions
        else "volunteers.consents.read_scoped"
    )
    return {"data": await repo.consent_counts(db, consent_scope(actor, settings))}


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
    [data] = await with_related(
        db,
        ConsentResponse,
        [await consents.reviewer_view(db, actor, settings, consent_id)],
    )
    return {"data": data}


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
                db,
                actor,
                settings,
                consent_id,
                "VERIFIED",
                data.comment,
                data.expected_updated_at,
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
                db,
                actor,
                settings,
                consent_id,
                "REVISION_REQUIRED",
                data.comment,
                data.expected_updated_at,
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
                db,
                actor,
                settings,
                consent_id,
                "REJECTED",
                data.comment,
                data.expected_updated_at,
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
    preview: bool = Query(False),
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
            row.document_file_id, actor=actor, authorize=allowed, preview=preview
        )
    }


@router.get(
    "/coordinator/volunteer-consents/{consent_id}/avatar-url",
    response_model=ApiResponse[DownloadResponse | None],
)
@router.get(
    "/admin/volunteer-consents/{consent_id}/avatar-url",
    response_model=ApiResponse[DownloadResponse | None],
)
async def review_avatar(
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
    return {
        "data": await avatar_download(files, actor, user_id=row.volunteer_user_id)
        if row.volunteer_user_id
        else None
    }
