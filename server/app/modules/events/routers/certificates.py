import uuid
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.audit.services.capture import record_access
from app.modules.events.repositories import events as events_repo
from app.modules.events.routers.common import page_meta
from app.modules.events.schemas import (
    CertificateCidCheckInput,
    CertificateCidCheckRead,
    CertificatePreviewRead,
    CertificateRevocationInput,
    IssuedCertificateRead,
    MyCertificateRead,
    OwnedCertificateRead,
    PublicCertificateVerificationRead,
)
from app.modules.events.services import (
    certificate_issuance as certificate_issuance_service,
)
from app.modules.events.services import (
    certificate_records as certificate_records_service,
)
from app.modules.events.services import (
    certificate_verification as certificate_verification_service,
)
from app.modules.events.services import event_access as event_access_service
from app.modules.events.services.certificate_output import (
    certificate_pdf,
    certificate_pdf_response,
)
from app.modules.files.routers.dependencies import get_file_service
from app.modules.files.services.files import FileService
from app.modules.permissions.services import require_permission
from app.modules.permissions.services.authorization import get_current_user
from app.modules.users.models import User
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    pagination_params,
)

router = APIRouter(prefix="/api/v1/events", tags=["events"])


@router.get(
    "/certificates/verify/{reference}",
    response_model=ApiResponse[PublicCertificateVerificationRead],
)
async def verify_public_certificate(
    reference: str = Path(min_length=1, max_length=64),
    response: Response = None,  # type: ignore[assignment]
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[PublicCertificateVerificationRead]:
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Robots-Tag"] = "noindex"
    return ApiResponse(
        message="Certificate verification retrieved successfully",
        data=PublicCertificateVerificationRead.model_validate(
            await certificate_verification_service.public_certificate_verification(
                session, reference
            )
        ),
    )


@router.get(
    "/certificates/verify/{reference}/preview",
    response_model=ApiResponse[CertificatePreviewRead],
)
async def preview_public_certificate(
    reference: str = Path(min_length=1, max_length=64),
    response: Response = None,  # type: ignore[assignment]
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[CertificatePreviewRead]:
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Robots-Tag"] = "noindex"
    return ApiResponse(
        message="Certificate picture retrieved successfully",
        data=CertificatePreviewRead(
            html=await certificate_verification_service.public_certificate_preview(
                session, reference
            )
        ),
    )


@router.get(
    "/certificates",
    response_model=PaginatedApiResponse[IssuedCertificateRead],
)
async def list_issued_certificates(
    search: str | None = Query(default=None, max_length=120),
    kind: Literal["EVENT", "BADGE"] | None = None,
    status_filter: Literal["ISSUED", "REVOKED"] | None = Query(
        default=None, alias="status"
    ),
    pagination: PaginationParams = Depends(pagination_params),
    actor: User = Depends(require_permission("certificates.revoke")),
    session: AsyncSession = Depends(get_db),
) -> PaginatedApiResponse[IssuedCertificateRead]:
    rows, total = await certificate_records_service.list_certificates(
        session,
        offset=pagination.offset,
        limit=pagination.page_size,
        search=search,
        kind=kind,
        status=status_filter,
    )
    return PaginatedApiResponse(
        message="Certificates retrieved successfully",
        data=[IssuedCertificateRead.model_validate(row) for row in rows],
        meta=page_meta(pagination, total),
    )


@router.get(
    "/certificates/me",
    response_model=PaginatedApiResponse[OwnedCertificateRead],
)
async def list_my_certificates(
    response: Response,
    pagination: PaginationParams = Depends(pagination_params),
    actor: User = Depends(require_permission("profile.read")),
    session: AsyncSession = Depends(get_db),
) -> PaginatedApiResponse[OwnedCertificateRead]:
    response.headers["Cache-Control"] = "private, no-store"
    rows, total = await certificate_records_service.list_owned_certificates(
        session, actor.id, offset=pagination.offset, limit=pagination.page_size
    )
    return PaginatedApiResponse(
        data=[OwnedCertificateRead.model_validate(row) for row in rows],
        meta=page_meta(pagination, total),
    )


@router.get("/certificates/me/{certificate_id}/pdf")
async def download_my_certificate(
    certificate_id: uuid.UUID,
    inline: bool = Query(default=False),
    actor: User = Depends(require_permission("profile.read")),
    files: FileService = Depends(get_file_service),
    session: AsyncSession = Depends(get_db),
) -> Response:
    row = await certificate_records_service.volunteer_certificate(
        session, actor.id, certificate_id=certificate_id
    )
    code = row.certificate_code
    pdf = await certificate_pdf(session, files, row)
    return certificate_pdf_response(pdf, code, inline=inline)


@router.get(
    "/{event_id}/certificate/me",
    response_model=ApiResponse[MyCertificateRead],
)
async def my_event_certificate(
    event_id: uuid.UUID,
    response: Response,
    actor: User = Depends(require_permission("activities.read")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[MyCertificateRead]:
    response.headers["Cache-Control"] = "no-store"
    row = await certificate_records_service.volunteer_certificate(
        session, actor.id, event_id=event_id
    )
    return ApiResponse(
        message="Event participation certificate retrieved successfully",
        data=MyCertificateRead.model_validate(
            certificate_records_service.volunteer_certificate_read(row)
        ),
    )


@router.get("/{event_id}/certificate/me/pdf")
async def download_my_event_certificate(
    event_id: uuid.UUID,
    inline: bool = Query(default=False),
    actor: User = Depends(require_permission("activities.read")),
    files: FileService = Depends(get_file_service),
    session: AsyncSession = Depends(get_db),
) -> Response:
    row = await certificate_records_service.volunteer_certificate(
        session, actor.id, event_id=event_id
    )
    code = row.certificate_code
    pdf = await certificate_pdf(session, files, row)
    return certificate_pdf_response(pdf, code, inline=inline)


@router.get("/certificates/badges/{award_id}/pdf")
async def download_my_badge_certificate(
    award_id: uuid.UUID,
    inline: bool = Query(default=False),
    actor: User = Depends(require_permission("profile.read")),
    files: FileService = Depends(get_file_service),
    session: AsyncSession = Depends(get_db),
) -> Response:
    row = await certificate_records_service.volunteer_certificate(
        session, actor.id, award_id=award_id
    )
    code = row.certificate_code
    pdf = await certificate_pdf(session, files, row)
    return certificate_pdf_response(pdf, code, inline=inline)


@router.get(
    "/{event_id}/certificates",
    response_model=PaginatedApiResponse[IssuedCertificateRead],
)
async def list_event_certificates(
    event_id: uuid.UUID,
    response: Response,
    search: str | None = Query(default=None, max_length=120),
    status_filter: Literal["ISSUED", "REVOKED"] | None = Query(
        default=None, alias="status"
    ),
    pagination: PaginationParams = Depends(pagination_params),
    actor: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> PaginatedApiResponse[IssuedCertificateRead]:
    response.headers["Cache-Control"] = "no-store"
    await certificate_records_service.require_certificate_list_access(
        session, actor.id, event_id
    )
    rows, total = await certificate_records_service.list_certificates(
        session,
        offset=pagination.offset,
        limit=pagination.page_size,
        event_id=event_id,
        search=search,
        status=status_filter,
    )
    return PaginatedApiResponse(
        message="Certificates retrieved successfully",
        data=[IssuedCertificateRead.model_validate(row) for row in rows],
        meta=page_meta(pagination, total),
    )


@router.post(
    "/certificates/{certificate_id}/verify-cid",
    response_model=ApiResponse[CertificateCidCheckRead],
)
async def verify_certificate_cid(
    certificate_id: uuid.UUID,
    data: CertificateCidCheckInput,
    response: Response,
    actor: User = Depends(require_permission("events.read")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[CertificateCidCheckRead]:
    response.headers["Cache-Control"] = "no-store"
    from app.modules.events.models import EventCertificate

    certificate = await session.get(EventCertificate, certificate_id)
    if certificate is None or certificate.event_id is None:
        raise HTTPException(404, "Event certificate not found")
    event = await events_repo.get_event(session, certificate.event_id)
    if event is None:
        raise HTTPException(404, "Event not found")
    await event_access_service.require_event_management_access(session, event, actor.id)
    matches = await certificate_verification_service.verify_certificate_cid(
        session, certificate_id, data.cid
    )
    # The checked CID itself must never reach the audit history.
    await record_access(
        session,
        actor.id,
        "CERTIFICATE_CID_CHECKED",
        "event_certificate",
        certificate_id,
        {"matched": matches},
    )
    return ApiResponse(
        message="CID check completed", data=CertificateCidCheckRead(matches=matches)
    )


@router.post("/certificates/{certificate_id}/revoke")
async def revoke_issued_certificate(
    certificate_id: uuid.UUID,
    data: CertificateRevocationInput,
    actor: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[None]:
    # Event managers may revoke their event's certificates; holders of
    # certificates.revoke may revoke any certificate. The service checks both.
    await certificate_issuance_service.revoke_certificate(
        session, certificate_id, actor.id, data.reason
    )
    return ApiResponse(message="Certificate revoked successfully", data=None)
