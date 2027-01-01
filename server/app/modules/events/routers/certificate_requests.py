import uuid

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.events.schemas.certificate_requests import (
    CertificateApprovalInput,
    CertificateRejectionInput,
    CertificateRequestInput,
    CertificateRequestRead,
    CertificateRequestStatus,
    CertificateReviewRead,
    DirectCertificateIssuanceInput,
    EventCertificateRequestsRead,
)
from app.modules.events.services import (
    certificate_request_views as certificate_request_views_service,
)
from app.modules.events.services import (
    certificate_requests as certificate_requests_service,
)
from app.modules.permissions.services import require_permission
from app.modules.users.models import User
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    pagination_params,
)

router = APIRouter(prefix="/api/v1/events", tags=["events"])


@router.get(
    "/certificate-requests",
    response_model=PaginatedApiResponse[CertificateRequestRead],
)
async def list_certificate_requests(
    response: Response,
    status_filter: CertificateRequestStatus | None = Query(
        default=None, alias="status"
    ),
    pagination: PaginationParams = Depends(pagination_params),
    actor: User = Depends(require_permission("certificates.review_events")),
    session: AsyncSession = Depends(get_db),
) -> PaginatedApiResponse[CertificateRequestRead]:
    response.headers["Cache-Control"] = "no-store"
    data, meta = await certificate_request_views_service.review_queue(
        session, pagination, status_filter
    )
    return PaginatedApiResponse(data=data, meta=meta)


@router.get(
    "/certificate-requests/summary",
    response_model=ApiResponse[dict[str, int]],
)
async def certificate_request_counts(
    response: Response,
    actor: User = Depends(require_permission("certificates.review_events")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict[str, int]]:
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        data=await certificate_request_views_service.review_queue_counts(session)
    )


@router.get(
    "/certificate-requests/{request_id}",
    response_model=ApiResponse[CertificateReviewRead],
)
async def get_certificate_request_review(
    request_id: uuid.UUID,
    response: Response,
    actor: User = Depends(require_permission("certificates.review_events")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[CertificateReviewRead]:
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        data=await certificate_request_views_service.review_details(session, request_id)
    )


@router.post(
    "/certificate-requests/{request_id}/approve",
    response_model=ApiResponse[CertificateRequestRead],
)
async def approve_certificate_request(
    request_id: uuid.UUID,
    data: CertificateApprovalInput,
    actor: User = Depends(require_permission("certificates.review_events")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[CertificateRequestRead]:
    return ApiResponse(
        data=await certificate_requests_service.decide_certificate_request(
            session, request_id, actor.id, recipient_version=data.recipient_version
        )
    )


@router.post(
    "/certificate-requests/{request_id}/reject",
    response_model=ApiResponse[CertificateRequestRead],
)
async def reject_certificate_request(
    request_id: uuid.UUID,
    data: CertificateRejectionInput,
    actor: User = Depends(require_permission("certificates.review_events")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[CertificateRequestRead]:
    return ApiResponse(
        data=await certificate_requests_service.decide_certificate_request(
            session, request_id, actor.id, rejection_reason=data.reason
        )
    )


@router.post(
    "/certificate-requests/{request_id}/retry",
    response_model=ApiResponse[CertificateRequestRead],
)
async def retry_certificate_request(
    request_id: uuid.UUID,
    actor: User = Depends(require_permission("certificates.review_events")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[CertificateRequestRead]:
    return ApiResponse(
        data=await certificate_requests_service.retry_approved_issuance(
            session, request_id, actor.id
        )
    )


@router.get(
    "/{event_id}/certificate-requests",
    response_model=ApiResponse[EventCertificateRequestsRead],
)
async def get_event_certificate_requests(
    event_id: uuid.UUID,
    response: Response,
    actor: User = Depends(require_permission("events.update")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventCertificateRequestsRead]:
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        data=await certificate_request_views_service.event_certificate_requests(
            session, event_id, actor.id
        )
    )


@router.post(
    "/{event_id}/certificate-requests",
    response_model=ApiResponse[CertificateRequestRead],
)
async def submit_event_certificate_request(
    event_id: uuid.UUID,
    data: CertificateRequestInput,
    actor: User = Depends(require_permission("events.update")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[CertificateRequestRead]:
    return ApiResponse(
        data=await certificate_requests_service.submit_certificate_request(
            session, event_id, actor.id, data.rationale
        )
    )


@router.post(
    "/{event_id}/certificate-requests/issue",
    response_model=ApiResponse[CertificateRequestRead],
    dependencies=[Depends(require_permission("events.update"))],
)
async def issue_event_certificates_directly(
    event_id: uuid.UUID,
    data: DirectCertificateIssuanceInput,
    actor: User = Depends(require_permission("certificates.issue_events")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[CertificateRequestRead]:
    return ApiResponse(
        data=await certificate_requests_service.issue_event_certificates_directly(
            session, event_id, actor.id, data.rationale, data.recipient_version
        )
    )
