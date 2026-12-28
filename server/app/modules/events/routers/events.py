import asyncio
import base64
import re
import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Literal

from fastapi import (
    APIRouter,
    Depends,
    Form,
    HTTPException,
    Path,
    Query,
    Response,
    UploadFile,
    status,
)
from fastapi import (
    File as FastAPIFile,
)
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.modules.audit.capture import capture, record_access
from app.modules.events import repositories as repo
from app.modules.events.models import (
    EventCertificateTemplateAsset,
    EventSession,
    EventSessionFile,
)
from app.modules.events.schemas import (
    CertificateCidCheckInput,
    CertificateCidCheckRead,
    CertificatePreviewRead,
    CertificateRevocationInput,
    EventAttendanceQrs,
    EventAttendanceScanInput,
    EventAttendanceScanRead,
    EventAttendanceStatusRead,
    EventAttendanceUpdateInput,
    EventBulkAttendanceInput,
    EventBulkAttendanceRead,
    EventCancelInput,
    EventCertificateTemplateInput,
    EventCertificateTemplateRead,
    EventChangeRequestRead,
    EventChangeReviewInput,
    EventDraftCreateInput,
    EventDraftInput,
    EventFeedbackInput,
    EventFeedbackQuestionsInput,
    EventFeedbackRead,
    EventFeedbackSummary,
    EventMyFeedbackRead,
    EventMyParticipationRead,
    EventMyParticipationSummaryRead,
    EventOpportunityRead,
    EventRead,
    EventRegistrationRead,
    EventRegistrationResult,
    EventReportInput,
    EventReportListRead,
    EventReportRead,
    EventReportSummary,
    EventReviewInput,
    EventServiceHoursInput,
    EventSessionAttachmentInput,
    EventSessionAttachmentRead,
    EventSessionAttendanceSummaryRead,
    EventSubmissionPolicy,
    EventSummary,
    EventVolunteerDetailRead,
    EventWaitlistPromotionInput,
    EventWaitlistPromotionRead,
    EventWithdrawalInput,
    IssuedCertificateRead,
    MyCertificateRead,
    OwnedCertificateRead,
    PublicCertificateVerificationRead,
)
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
from app.modules.events.schemas.event import (
    EventEditorOptions,
    EventFeedbackAnswerRead,
    EventReportRevisionInput,
    EventScheduleCheck,
)
from app.modules.events.schemas.settings import EventSettingsRead, EventSettingsUpdate
from app.modules.events.services import certificate_issuance, certificate_requests
from app.modules.events.services import events as service
from app.modules.events.services import settings as event_settings
from app.modules.events.services.certificate_designs import (
    CertificateDetails,
    CertificateFacts,
    CertificateSignatory,
    render_certificate,
)
from app.modules.events.services.certificate_output import (
    certificate_pdf,
    certificate_pdf_response,
    load_certificate_image,
)
from app.modules.events.services.certificate_pdf import render_certificate_pdf
from app.modules.events.services.options import editor_options
from app.modules.files.constants import (
    GENERAL_PRIVATE_DOCUMENT,
    GENERAL_PRIVATE_IMAGE,
    FileStatus,
)
from app.modules.files.models import File
from app.modules.files.policies.access import FileActor
from app.modules.files.routers.dependencies import (
    get_file_actor,
    get_file_service,
    require_any_file_permission,
)
from app.modules.files.schemas import DownloadResponse
from app.modules.files.services.files import FileService
from app.modules.files.services.validation import content_disposition
from app.modules.onboarding.services.common import (
    WorkflowActor,
    require_actor_permission,
)
from app.modules.permissions.services import require_permission
from app.modules.permissions.services.authorization import get_current_user
from app.modules.service_hours.contributions import creator_credit_eligible
from app.modules.users.models import User
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    pagination_params,
)
from app.shared.responses import PaginationMeta

router = APIRouter(prefix="/api/v1/events", tags=["events"])


def _event_export_content_disposition(
    event_title: str, description: str, extension: str
) -> str:
    safe_title = re.sub(r'[\x00-\x1f\x7f<>:"/\\|?*]+', "-", event_title)
    safe_title = " ".join(safe_title.split()).strip(" .-")[:120].rstrip(" .-")
    return content_disposition(f"{safe_title or 'Event'} - {description}.{extension}")


def _page_meta(pagination: PaginationParams, total: int) -> PaginationMeta:
    pages = max(1, -(-total // pagination.page_size))
    return PaginationMeta(
        page=pagination.page,
        page_size=pagination.page_size,
        total_items=total,
        total_pages=pages,
        has_next=pagination.page < pages,
        has_previous=pagination.page > 1,
    )


@router.get(
    "/certificate-templates",
    response_model=ApiResponse[list[EventCertificateTemplateRead]],
)
async def list_certificate_templates(
    actor: User = Depends(require_permission("certificate_templates.read")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[EventCertificateTemplateRead]]:
    return ApiResponse(
        message="Certificate templates retrieved successfully",
        data=await service.list_certificate_templates(session),
    )


@router.get("/certificate-templates/{template_id}/assets/{file_id}")
async def get_certificate_template_asset(
    template_id: uuid.UUID,
    file_id: uuid.UUID,
    actor: User = Depends(require_permission("certificate_templates.read")),
    files: FileService = Depends(get_file_service),
    session: AsyncSession = Depends(get_db),
) -> Response:
    asset = await session.get(EventCertificateTemplateAsset, (template_id, file_id))
    if asset is None:
        raise HTTPException(404, "Certificate image not found")
    data_uri, _ = await load_certificate_image(session, files, file_id)
    media_type, encoded = data_uri.removeprefix("data:").split(";base64,", 1)
    return Response(
        base64.b64decode(encoded),
        media_type=media_type,
        headers={
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


async def _draft_signature_images(
    session: AsyncSession,
    files: FileService,
    actor_id: uuid.UUID,
    data: EventCertificateTemplateInput,
) -> dict[uuid.UUID, tuple[str, str]]:
    """Load the draft's signature images: the actor's uploads or saved assets."""
    images: dict[uuid.UUID, tuple[str, str]] = {}
    for signatory in data.signatories:
        file_id = signatory.file_id
        if file_id is None:
            continue
        file = await session.get(File, file_id)
        attached = await session.scalar(
            select(EventCertificateTemplateAsset.file_id)
            .where(EventCertificateTemplateAsset.file_id == file_id)
            .limit(1)
        )
        if file is None or (attached is None and file.uploaded_by_user_id != actor_id):
            raise HTTPException(
                422, "A signature image is unavailable. Upload it again."
            )
        images[file_id] = await load_certificate_image(
            session, files, file_id, signature=True
        )
    return images


def _draft_facts(
    data: EventCertificateTemplateInput,
    images: dict[uuid.UUID, tuple[str, str]],
) -> CertificateFacts:
    now = datetime.now(UTC)
    kind = data.kind
    return CertificateFacts(
        certificate_code=f"YVIA-{now.year}-XXXX-XXXX",
        kind=kind,
        recipient_name="Volunteer name",
        title=data.title,
        statement=data.statement,
        event_title="Event name" if kind == "EVENT" else None,
        badge_name="Badge name" if kind == "BADGE" else None,
        event_type_name="Event type",
        event_start=now,
        event_end=now,
        verified_hours=Decimal("4.00"),
        issued_at=now,
        signatories=[
            CertificateSignatory(
                name=item.name,
                title=item.title,
                file_id=str(item.file_id) if item.file_id else None,
                sha256=images[item.file_id][1] if item.file_id else None,
            )
            for item in data.signatories
        ],
        details=CertificateDetails(
            event_date=data.show_event_date,
            hours=data.show_hours,
            event_type=data.show_event_type,
        ),
        design=data.design,
    )


def _draft_html(
    data: EventCertificateTemplateInput, images: dict[uuid.UUID, tuple[str, str]]
) -> str:
    facts = _draft_facts(data, images)
    return render_certificate(
        facts,
        f"{get_settings().frontend_url.rstrip('/')}/verify/{facts.certificate_code}",
        {str(file_id): image for file_id, (image, _) in images.items()},
    )


def _pdf_response(pdf: bytes, filename: str) -> Response:
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={
            "Cache-Control": "private, no-store",
            "Content-Disposition": f'inline; filename="{filename}"',
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.post(
    "/certificate-templates/preview",
    response_model=ApiResponse[CertificatePreviewRead],
)
async def preview_certificate_template(
    data: EventCertificateTemplateInput,
    actor: User = Depends(require_permission("certificate_templates.create")),
    files: FileService = Depends(get_file_service),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[CertificatePreviewRead]:
    images = await _draft_signature_images(session, files, actor.id, data)
    return ApiResponse(
        message="Certificate preview generated",
        data=CertificatePreviewRead(html=_draft_html(data, images)),
    )


@router.post("/certificate-templates/preview/pdf")
async def preview_certificate_template_pdf(
    data: EventCertificateTemplateInput,
    actor: User = Depends(require_permission("certificate_templates.create")),
    files: FileService = Depends(get_file_service),
    session: AsyncSession = Depends(get_db),
) -> Response:
    images = await _draft_signature_images(session, files, actor.id, data)
    document = _draft_html(data, images)
    await session.rollback()
    try:
        pdf = await render_certificate_pdf(document, landscape=True)
    except Exception as error:
        raise HTTPException(
            503,
            "Certificate preview is unavailable. Check the API host's Chromium installation.",
        ) from error
    return _pdf_response(pdf, "Certificate-sample.pdf")


@router.get("/certificate-templates/active/preview/pdf")
async def preview_active_certificate_template(
    actor: FileActor = Depends(
        require_any_file_permission(
            "events.create", "events.update", "certificate_templates.read"
        )
    ),
    files: FileService = Depends(get_file_service),
    session: AsyncSession = Depends(get_db),
) -> Response:
    template = await service.active_template_for_preview(session, "EVENT")
    data = EventCertificateTemplateInput.model_validate(
        {
            "kind": "EVENT",
            "template_name": template.template_name,
            "design": template.design or "CLASSIC",
            "title": template.certificate_title,
            "statement": template.participation_text,
            "show_event_date": template.show_event_date,
            "show_event_type": template.show_event_type,
            "show_hours": template.show_hours,
            "signatories": [
                {
                    "name": block.get("name", ""),
                    "title": block.get("title", ""),
                    "file_id": block.get("file_id"),
                }
                for block in template.signature_blocks or []
                if block.get("name", "").strip()
            ],
        }
    )
    images = {
        item.file_id: await load_certificate_image(
            session, files, item.file_id, signature=True
        )
        for item in data.signatories
        if item.file_id is not None
    }
    document = _draft_html(data, images)
    await session.rollback()
    try:
        pdf = await render_certificate_pdf(document, landscape=True)
    except Exception as error:
        raise HTTPException(
            503,
            "Certificate preview is unavailable. Check the API host's Chromium installation.",
        ) from error
    return _pdf_response(pdf, "Active-certificate-sample.pdf")


@router.post(
    "/certificate-templates",
    response_model=ApiResponse[EventCertificateTemplateRead],
    status_code=status.HTTP_201_CREATED,
)
async def create_certificate_template_version(
    data: EventCertificateTemplateInput,
    actor: User = Depends(require_permission("certificate_templates.create")),
    file_actor: FileActor = Depends(get_file_actor),
    files: FileService = Depends(get_file_service),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventCertificateTemplateRead]:
    if file_actor.user_id != actor.id:
        raise HTTPException(403, "Certificate asset uploader does not match actor")
    digests: dict[uuid.UUID, str] = {}
    for signatory in data.signatories:
        file_id = signatory.file_id
        if file_id is None:
            continue
        attached = await session.scalar(
            select(EventCertificateTemplateAsset.file_id)
            .where(EventCertificateTemplateAsset.file_id == file_id)
            .limit(1)
        )
        if attached is None:
            await files.promote_file(
                file_actor, file_id, allowed_purposes={GENERAL_PRIVATE_IMAGE}
            )
        _, digests[file_id] = await load_certificate_image(session, files, file_id)
    return ApiResponse(
        message="Certificate template version saved successfully",
        data=await service.create_certificate_template_version(
            session, data, actor.id, digests
        ),
    )


@router.post(
    "/certificate-templates/{template_id}/activate",
    response_model=ApiResponse[EventCertificateTemplateRead],
)
async def activate_certificate_template_version(
    template_id: uuid.UUID,
    actor: User = Depends(require_permission("certificate_templates.activate")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventCertificateTemplateRead]:
    return ApiResponse(
        message="Certificate template version activated successfully",
        data=await service.activate_certificate_template_version(
            session, template_id, actor.id
        ),
    )


@router.delete(
    "/certificate-templates/{template_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
)
async def delete_certificate_template_version(
    template_id: uuid.UUID,
    actor: User = Depends(require_permission("certificate_templates.delete")),
    session: AsyncSession = Depends(get_db),
) -> Response:
    await service.delete_certificate_template_version(session, template_id, actor.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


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
            await certificate_issuance.public_certificate_verification(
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
            html=await certificate_issuance.public_certificate_preview(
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
    rows, total = await certificate_issuance.list_certificates(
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
        meta=_page_meta(pagination, total),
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
    rows, total = await certificate_issuance.list_owned_certificates(
        session, actor.id, offset=pagination.offset, limit=pagination.page_size
    )
    return PaginatedApiResponse(
        data=[OwnedCertificateRead.model_validate(row) for row in rows],
        meta=_page_meta(pagination, total),
    )


@router.get("/certificates/me/{certificate_id}/pdf")
async def download_my_certificate(
    certificate_id: uuid.UUID,
    inline: bool = Query(default=False),
    actor: User = Depends(require_permission("profile.read")),
    files: FileService = Depends(get_file_service),
    session: AsyncSession = Depends(get_db),
) -> Response:
    row = await certificate_issuance.volunteer_certificate(
        session, actor.id, certificate_id=certificate_id
    )
    code = row.certificate_code
    pdf = await certificate_pdf(session, files, row)
    return certificate_pdf_response(pdf, code, inline=inline)


async def _attach_participant_avatar_url(
    session: AsyncSession,
    participant: EventRegistrationRead,
    file_actor: FileActor,
    files: FileService,
) -> None:
    participant.avatar_url = await _participant_avatar_url(
        session,
        participant.volunteer_user_id,
        participant.avatar_file_id,
        file_actor,
        files,
    )


async def _participant_avatar_url(
    session: AsyncSession,
    volunteer_user_id: uuid.UUID,
    avatar_file_id: uuid.UUID | None,
    file_actor: FileActor,
    files: FileService,
) -> str | None:
    if avatar_file_id is None:
        return None
    avatar_file = await session.get(File, avatar_file_id)
    if (
        avatar_file is None
        or avatar_file.uploaded_by_user_id != volunteer_user_id
        or avatar_file.purpose != "USER_AVATAR"
        or avatar_file.is_temporary
        or avatar_file.deleted_at is not None
    ):
        return None

    async def authorize(file: File) -> bool:
        return (
            file.id == avatar_file_id
            and file.uploaded_by_user_id == volunteer_user_id
            and file.purpose == "USER_AVATAR"
            and not file.is_temporary
            and file.deleted_at is None
        )

    download = await files.create_domain_download_url(
        avatar_file_id, actor=file_actor, authorize=authorize
    )
    return download.download_url


@router.get("/options", response_model=ApiResponse[EventEditorOptions])
async def options(
    _: FileActor = Depends(
        require_any_file_permission("events.read", "events.create", "events.update")
    ),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventEditorOptions]:
    return ApiResponse(data=await editor_options(session))


@router.get(
    "/my-participation",
    response_model=PaginatedApiResponse[EventMyParticipationRead],
)
async def my_event_participation(
    response: Response,
    actor: User = Depends(require_permission("activities.read")),
    session: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
    period: Literal["ALL", "UPCOMING", "COMPLETED"] = Query(default="ALL"),
    search: str | None = Query(default=None, max_length=255),
) -> PaginatedApiResponse[EventMyParticipationRead]:
    response.headers["Cache-Control"] = "no-store"
    data, meta = await service.list_my_participation(
        session, actor.id, pagination, period=period, search=search
    )
    return PaginatedApiResponse(
        message="Your event participation retrieved successfully",
        data=data,
        meta=meta,
    )


@router.get(
    "/my-participation/summary",
    response_model=ApiResponse[EventMyParticipationSummaryRead],
)
async def my_event_participation_summary(
    response: Response,
    actor: User = Depends(require_permission("activities.read")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventMyParticipationSummaryRead]:
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(data=await service.my_participation_summary(session, actor.id))


@router.get(
    "/my-feedback",
    response_model=PaginatedApiResponse[EventMyFeedbackRead],
)
async def my_event_feedback(
    response: Response,
    actor: User = Depends(require_permission("activities.read")),
    session: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
) -> PaginatedApiResponse[EventMyFeedbackRead]:
    response.headers["Cache-Control"] = "no-store"
    data, meta = await service.list_my_event_feedback(session, actor.id, pagination)
    return PaginatedApiResponse(
        message="Your completed event feedback retrieved successfully",
        data=data,
        meta=meta,
    )


@router.get(
    "/{event_id}/volunteer-view",
    response_model=ApiResponse[EventVolunteerDetailRead],
)
async def volunteer_event_detail(
    event_id: uuid.UUID,
    response: Response,
    actor: User = Depends(require_permission("activities.read")),
    session: AsyncSession = Depends(get_db),
    file_actor: FileActor = Depends(get_file_actor),
    files: FileService = Depends(get_file_service),
) -> ApiResponse[EventVolunteerDetailRead]:
    response.headers["Cache-Control"] = "no-store"
    detail = await service.volunteer_event_detail(session, event_id, actor.id)
    if detail.registered_count:
        for user_id, file_id in await service.participant_avatar_candidates(
            session, event_id, file_actor
        ):
            try:
                url = await _participant_avatar_url(
                    session, user_id, file_id, file_actor, files
                )
            except HTTPException:
                continue
            if url:
                detail.participant_avatar_urls.append(url)
    return ApiResponse(
        message="Volunteer event details retrieved successfully",
        data=detail,
    )


@router.get(
    "/{event_id}/feedback/summary",
    response_model=ApiResponse[EventFeedbackSummary],
)
async def event_feedback_summary(
    event_id: uuid.UUID,
    response: Response,
    actor: User = Depends(require_permission("events.read")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventFeedbackSummary]:
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        message="Event feedback summary retrieved successfully",
        data=await service.summarize_event_feedback(session, event_id, actor.id),
    )


@router.get(
    "/{event_id}/feedback/answers",
    response_model=PaginatedApiResponse[EventFeedbackAnswerRead],
)
async def event_feedback_answers(
    event_id: uuid.UUID,
    response: Response,
    question_id: uuid.UUID,
    search: str | None = Query(default=None, max_length=255),
    sort_by: Literal["newest", "oldest"] = "newest",
    pagination: PaginationParams = Depends(pagination_params),
    actor: User = Depends(require_permission("events.read")),
    session: AsyncSession = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    rows, meta = await service.list_event_feedback_answers(
        session,
        event_id,
        actor.id,
        pagination,
        question_id=question_id,
        search=search,
        sort_by=sort_by,
    )
    return {"data": rows, "meta": meta}


@router.get("/{event_id}/feedback/export")
async def export_event_feedback(
    event_id: uuid.UUID,
    file_format: Literal["csv", "xlsx"] = Query(default="csv", alias="format"),
    view: Literal["summary", "question", "individual"] = "individual",
    question_id: uuid.UUID | None = None,
    search: str | None = Query(default=None, max_length=255),
    rating: int | None = Query(default=None, ge=1, le=10),
    has_comment: bool = False,
    sort_by: Literal["newest", "oldest", "lowest_rating", "highest_rating"] = "newest",
    actor: User = Depends(require_permission("events.read")),
    session: AsyncSession = Depends(get_db),
) -> Response:
    event_title, content = await service.export_event_feedback(
        session,
        event_id,
        actor.id,
        file_format=file_format,
        view=view,
        question_id=question_id,
        search=search,
        rating=rating,
        has_comment=has_comment,
        sort_by=sort_by,
    )
    await record_access(
        session,
        actor.id,
        "EVENT_FEEDBACK_EXPORTED",
        "event",
        event_id,
        {"format": file_format, "type": view},
    )
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8"
        if file_format == "csv"
        else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Cache-Control": "no-store",
            "Content-Disposition": _event_export_content_disposition(
                event_title,
                "Feedback responses" if view == "individual" else f"Feedback {view}",
                file_format,
            ),
        },
    )


@router.delete(
    "/{event_id}/feedback",
    response_model=ApiResponse[int],
)
async def delete_event_feedback(
    event_id: uuid.UUID,
    actor: User = Depends(require_permission("events.update")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[int]:
    deleted_count = await service.delete_event_feedback(session, event_id, actor.id)
    return ApiResponse(
        message="Event feedback responses deleted successfully", data=deleted_count
    )


@router.delete("/{event_id}/feedback/{feedback_id}", status_code=204)
async def delete_event_feedback_response(
    event_id: uuid.UUID,
    feedback_id: uuid.UUID,
    actor: User = Depends(require_permission("events.update")),
    session: AsyncSession = Depends(get_db),
) -> None:
    await service.delete_event_feedback_response(
        session, event_id, feedback_id, actor.id
    )


@router.get(
    "/{event_id}/feedback",
    response_model=PaginatedApiResponse[EventFeedbackRead],
)
async def event_feedback(
    event_id: uuid.UUID,
    response: Response,
    actor: User = Depends(require_permission("events.read")),
    session: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
    search: str | None = Query(default=None, max_length=255),
    rating: int | None = Query(default=None, ge=1, le=10),
    has_comment: bool = Query(default=False),
    sort_by: Literal["newest", "oldest", "lowest_rating", "highest_rating"] = Query(
        default="newest"
    ),
) -> PaginatedApiResponse[EventFeedbackRead]:
    response.headers["Cache-Control"] = "no-store"
    data, meta = await service.list_event_feedback(
        session,
        event_id,
        actor.id,
        pagination,
        search=search,
        rating=rating,
        has_comment=has_comment,
        sort_by=sort_by,
    )
    return PaginatedApiResponse(
        message="Event feedback retrieved successfully", data=data, meta=meta
    )


@router.put(
    "/{event_id}/feedback-questions",
    response_model=ApiResponse[EventRead],
)
async def update_event_feedback_questions(
    event_id: uuid.UUID,
    data: EventFeedbackQuestionsInput,
    response: Response,
    actor: User = Depends(require_permission("events.update")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventRead]:
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        message="Event feedback questions updated successfully",
        data=await service.update_feedback_questions(session, event_id, data, actor.id),
    )


@router.put(
    "/{event_id}/service-hours",
    response_model=ApiResponse[EventRead],
)
async def update_event_service_hours(
    event_id: uuid.UUID,
    data: EventServiceHoursInput,
    response: Response,
    actor: User = Depends(require_permission("events.update")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventRead]:
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        message="Event service hours updated successfully",
        data=await service.update_event_service_hours(
            session, event_id, data, actor.id
        ),
    )


@router.get(
    "/{event_id}/change-request",
    response_model=ApiResponse[EventChangeRequestRead | None],
)
async def get_event_change_request(
    event_id: uuid.UUID,
    response: Response,
    actor: User = Depends(require_permission("events.read")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventChangeRequestRead | None]:
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        message="Event change request retrieved successfully",
        data=await service.get_event_change_request(session, event_id, actor.id),
    )


@router.post(
    "/{event_id}/change-request/review",
    response_model=ApiResponse[EventRead],
)
async def review_event_change_request(
    event_id: uuid.UUID,
    data: EventChangeReviewInput,
    response: Response,
    actor: User = Depends(require_permission("events.approve")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventRead]:
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        message="Event change request review saved successfully",
        data=await service.review_event_change_request(
            session, event_id, data, actor.id
        ),
    )


@router.put(
    "/{event_id}/feedback/me",
    response_model=ApiResponse[EventFeedbackRead],
)
async def submit_my_event_feedback(
    event_id: uuid.UUID,
    data: EventFeedbackInput,
    response: Response,
    actor: User = Depends(require_permission("registrations.create")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventFeedbackRead]:
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        message="Event feedback submitted successfully",
        data=await service.submit_event_feedback(session, event_id, data, actor.id),
    )


@router.get("/saved", response_model=PaginatedApiResponse[EventOpportunityRead])
async def saved_volunteer_events(
    response: Response,
    actor: User = Depends(require_permission("activities.read")),
    session: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
    search: str | None = Query(default=None, max_length=255),
    participation_format: Literal["IN_PERSON", "VIRTUAL", "HYBRID"] | None = None,
) -> PaginatedApiResponse[EventOpportunityRead]:
    response.headers["Cache-Control"] = "no-store"
    data, meta = await service.list_volunteer_opportunities(
        session,
        actor.id,
        pagination,
        search,
        saved_only=True,
        participation_format=participation_format,
    )
    return PaginatedApiResponse(
        message="Saved volunteer events retrieved successfully",
        data=data,
        meta=meta,
    )


@router.get("/opportunities", response_model=PaginatedApiResponse[EventOpportunityRead])
async def volunteer_event_opportunities(
    response: Response,
    actor: User = Depends(require_permission("activities.read")),
    session: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
    search: str | None = Query(default=None, max_length=255),
    participation_format: Literal["IN_PERSON", "VIRTUAL", "HYBRID"] | None = None,
    audience: Literal["ALL", "DESIGNATED", "ORGANIZATION"] = Query(default="ALL"),
) -> PaginatedApiResponse[EventOpportunityRead]:
    response.headers["Cache-Control"] = "no-store"
    data, meta = await service.list_volunteer_opportunities(
        session,
        actor.id,
        pagination,
        search,
        audience=audience,
        participation_format=participation_format,
    )
    return PaginatedApiResponse(
        message="Event opportunities retrieved successfully",
        data=data,
        meta=meta,
    )


@router.post("/{event_id}/saved", response_model=ApiResponse[None])
async def save_volunteer_event(
    event_id: uuid.UUID,
    response: Response,
    actor: User = Depends(require_permission("activities.read")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[None]:
    response.headers["Cache-Control"] = "no-store"
    await service.save_volunteer_event(session, event_id, actor.id)
    return ApiResponse(message="Event saved successfully", data=None)


@router.delete("/{event_id}/saved", response_model=ApiResponse[None])
async def unsave_volunteer_event(
    event_id: uuid.UUID,
    response: Response,
    actor: User = Depends(require_permission("activities.read")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[None]:
    response.headers["Cache-Control"] = "no-store"
    await service.unsave_volunteer_event(session, event_id, actor.id)
    return ApiResponse(message="Event removed from saved events", data=None)


@router.post(
    "/{event_id}/registrations",
    response_model=ApiResponse[EventRegistrationResult],
    status_code=status.HTTP_201_CREATED,
)
async def register_for_event(
    event_id: uuid.UUID,
    response: Response,
    actor: User = Depends(require_permission("registrations.create")),
    session: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[EventRegistrationResult]:
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        message="Registered for event successfully",
        data=await service.register_for_event(
            session, event_id, actor.id, settings=settings
        ),
    )


@router.post(
    "/{event_id}/registrations/waitlist",
    response_model=ApiResponse[EventRegistrationResult],
    status_code=status.HTTP_201_CREATED,
)
async def join_event_waitlist(
    event_id: uuid.UUID,
    response: Response,
    actor: User = Depends(require_permission("registrations.create")),
    session: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[EventRegistrationResult]:
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        message="Joined event waitlist",
        data=await service.register_for_event(
            session, event_id, actor.id, settings=settings, join_waitlist=True
        ),
    )


@router.delete("/{event_id}/registrations/me", response_model=ApiResponse[None])
async def cancel_my_event_registration(
    event_id: uuid.UUID,
    data: EventWithdrawalInput,
    response: Response,
    actor: User = Depends(require_permission("registrations.cancel")),
    session: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[None]:
    response.headers["Cache-Control"] = "no-store"
    await service.cancel_my_registration(
        session, event_id, actor.id, data.reason, settings=settings
    )
    return ApiResponse(message="Event registration cancelled", data=None)


@router.get(
    "/{event_id}/participants",
    response_model=PaginatedApiResponse[EventRegistrationRead],
)
async def event_participants(
    event_id: uuid.UUID,
    response: Response,
    actor: User = Depends(require_permission("registrations.read")),
    session: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
    file_actor: FileActor = Depends(get_file_actor),
    files: FileService = Depends(get_file_service),
    search: str | None = Query(default=None, max_length=255),
    attendance_status: Literal["NOT_MARKED", "PRESENT", "ABSENT", "REVIEW_REQUIRED"]
    | None = None,
    registration_status: Literal["REGISTERED", "WAITLISTED", "CANCELLED"] | None = None,
    session_id: uuid.UUID | None = None,
) -> PaginatedApiResponse[EventRegistrationRead]:
    response.headers["Cache-Control"] = "no-store"
    from app.modules.permissions.repositories import get_user_permission_codes

    if "events.read" not in await get_user_permission_codes(session, actor.id):
        raise HTTPException(403, "Missing required permission: events.read")
    event = await repo.get_event(session, event_id)
    if event is None:
        raise HTTPException(404, "Event not found")
    is_admin, can_review = await service.event_visibility_context(session, actor.id)
    await service.require_event_visible(
        session,
        event,
        actor.id,
        is_admin=is_admin,
        can_review=can_review,
        read_only=True,
    )
    participants, meta = await service.list_event_participants(
        session,
        event,
        pagination,
        search=search,
        attendance_status=attendance_status,
        registration_status=registration_status,
        session_id=session_id,
    )
    for participant in participants:
        await _attach_participant_avatar_url(session, participant, file_actor, files)
    return PaginatedApiResponse(
        message="Event participants retrieved successfully",
        data=participants,
        meta=meta,
    )


@router.post(
    "/{event_id}/waitlist/promote",
    response_model=ApiResponse[EventWaitlistPromotionRead],
)
async def promote_event_waitlist(
    event_id: uuid.UUID,
    data: EventWaitlistPromotionInput,
    response: Response,
    actor: User = Depends(require_permission("checkins.record")),
    session: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[EventWaitlistPromotionRead]:
    response.headers["Cache-Control"] = "no-store"
    from app.modules.permissions.repositories import get_user_permission_codes

    permissions = await get_user_permission_codes(session, actor.id)
    if not {"events.read", "registrations.read"}.issubset(permissions):
        raise HTTPException(403, "Participant access required")
    if data.increase_capacity and "events.update" not in permissions:
        raise HTTPException(
            403, "Event editing permission is required to increase capacity"
        )
    promoted = await service.promote_waitlist_prefix(
        session, event_id, actor.id, data, settings=settings
    )
    return ApiResponse(
        message="Waitlist promotion completed",
        data=promoted,
    )


@router.get("/{event_id}/participants/export")
async def export_event_participants(
    event_id: uuid.UUID,
    file_format: Literal["csv", "xlsx"] = Query(default="xlsx", alias="format"),
    actor: User = Depends(require_permission("registrations.read")),
    session: AsyncSession = Depends(get_db),
    search: str | None = Query(default=None, max_length=255),
    attendance_status: Literal["NOT_MARKED", "PRESENT", "ABSENT", "REVIEW_REQUIRED"]
    | None = None,
    registration_status: Literal["REGISTERED", "CANCELLED"] | None = None,
    session_id: uuid.UUID | None = None,
) -> Response:
    from app.modules.permissions.repositories import get_user_permission_codes

    if "events.read" not in await get_user_permission_codes(session, actor.id):
        raise HTTPException(403, "Missing required permission: events.read")
    event = await repo.get_event(session, event_id)
    if event is None:
        raise HTTPException(404, "Event not found")
    is_admin, can_review = await service.event_visibility_context(session, actor.id)
    await service.require_event_visible(
        session,
        event,
        actor.id,
        is_admin=is_admin,
        can_review=can_review,
        read_only=True,
    )
    content = await service.export_event_participants(
        session,
        event,
        file_format=file_format,
        search=search,
        attendance_status=attendance_status,
        registration_status=registration_status,
        session_id=session_id,
    )
    await record_access(
        session,
        actor.id,
        "EVENT_PARTICIPANTS_EXPORTED",
        "event",
        event_id,
        {"format": file_format},
    )
    selected_session = next(
        (item for item in event.sessions if item.id == session_id), None
    )
    export_description = (
        f"Attendance day {selected_session.session_order + 1} - "
        f"{selected_session.session_date.isoformat()}"
        if selected_session is not None
        else "Attendance roster"
    )
    media_type = (
        "text/csv; charset=utf-8"
        if file_format == "csv"
        else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    response = Response(
        content=content,
        media_type=media_type,
        headers={
            "Cache-Control": "no-store",
            "Content-Disposition": _event_export_content_disposition(
                event.title, export_description, file_format
            ),
            "X-Content-Type-Options": "nosniff",
        },
    )
    return response


@router.get(
    "/{event_id}/participants/attendance-summary",
    response_model=ApiResponse[EventSessionAttendanceSummaryRead],
)
async def event_session_attendance_summary(
    event_id: uuid.UUID,
    session_id: uuid.UUID,
    response: Response,
    actor: User = Depends(require_permission("registrations.read")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventSessionAttendanceSummaryRead]:
    response.headers["Cache-Control"] = "no-store"
    from app.modules.permissions.repositories import get_user_permission_codes

    if "events.read" not in await get_user_permission_codes(session, actor.id):
        raise HTTPException(403, "Missing required permission: events.read")
    event = await repo.get_event(session, event_id)
    if event is None:
        raise HTTPException(404, "Event not found")
    is_admin, can_review = await service.event_visibility_context(session, actor.id)
    await service.require_event_visible(
        session,
        event,
        actor.id,
        is_admin=is_admin,
        can_review=can_review,
        read_only=True,
    )
    summary = await service.event_session_attendance_summary(session, event, session_id)
    return ApiResponse(
        message="Session attendance summary retrieved successfully",
        data=summary,
    )


@router.get(
    "/{event_id}/participants/{registration_id}",
    response_model=ApiResponse[EventRegistrationRead],
)
async def get_event_participant(
    event_id: uuid.UUID,
    registration_id: uuid.UUID,
    response: Response,
    actor: User = Depends(require_permission("registrations.read")),
    session: AsyncSession = Depends(get_db),
    file_actor: FileActor = Depends(get_file_actor),
    files: FileService = Depends(get_file_service),
) -> ApiResponse[EventRegistrationRead]:
    response.headers["Cache-Control"] = "no-store"
    from app.modules.permissions.repositories import get_user_permission_codes

    if "events.read" not in await get_user_permission_codes(session, actor.id):
        raise HTTPException(403, "Missing required permission: events.read")
    event = await repo.get_event(session, event_id)
    if event is None:
        raise HTTPException(404, "Event not found")
    is_admin, can_review = await service.event_visibility_context(session, actor.id)
    await service.require_event_visible(
        session,
        event,
        actor.id,
        is_admin=is_admin,
        can_review=can_review,
        read_only=True,
    )
    participant = await service.read_event_participant(session, event, registration_id)
    await _attach_participant_avatar_url(session, participant, file_actor, files)
    return ApiResponse(
        message="Event participant retrieved successfully",
        data=participant,
    )


@router.patch(
    "/{event_id}/participants/{registration_id}/attendance",
    response_model=ApiResponse[EventRegistrationRead],
)
async def update_participant_attendance(
    event_id: uuid.UUID,
    registration_id: uuid.UUID,
    data: EventAttendanceUpdateInput,
    response: Response,
    actor: User = Depends(require_permission("checkins.record")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventRegistrationRead]:
    response.headers["Cache-Control"] = "no-store"
    event = await repo.get_event(session, event_id, lock=True)
    if event is None:
        raise HTTPException(404, "Event not found")
    await service.require_event_management_access(session, event, actor.id)
    return ApiResponse(
        message="Participant attendance updated successfully",
        data=await service.update_participant_attendance(
            session, event, registration_id, data, actor.id
        ),
    )


@router.patch(
    "/{event_id}/participants/bulk-attendance",
    response_model=ApiResponse[EventBulkAttendanceRead],
)
async def bulk_update_participant_attendance(
    event_id: uuid.UUID,
    data: EventBulkAttendanceInput,
    response: Response,
    actor: User = Depends(require_permission("checkins.record")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventBulkAttendanceRead]:
    response.headers["Cache-Control"] = "no-store"
    event = await repo.get_event(session, event_id, lock=True)
    if event is None:
        raise HTTPException(404, "Event not found")
    await service.require_event_management_access(session, event, actor.id)
    updated_ids = await service.bulk_update_participant_attendance(
        session,
        event,
        data.registration_ids,
        data.action,
        actor.id,
        session_id=data.session_id,
    )
    return ApiResponse(
        message="Participant attendance updated successfully",
        data=EventBulkAttendanceRead(
            action=data.action,
            updated_count=len(updated_ids),
            updated_ids=updated_ids,
        ),
    )


@router.post("/{event_id}/participants/attendance/import")
async def import_participant_attendance(
    event_id: uuid.UUID,
    file: UploadFile = FastAPIFile(...),
    session_id: uuid.UUID | None = Form(None),
    actor: User = Depends(require_permission("checkins.record")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[dict[str, int | uuid.UUID | None]]:
    content = await file.read(5 * 1024 * 1024 + 1)
    rows = service.parse_event_attendance_import(
        content, file.filename or "attendance.csv"
    )
    event = await repo.get_event(session, event_id, lock=True)
    if event is None:
        raise HTTPException(404, "Event not found")
    await service.require_event_management_access(session, event, actor.id)
    result = await service.import_event_attendance(
        session, event, rows, actor.id, session_id=session_id
    )
    return ApiResponse(message="Attendance imported successfully", data=result)


@router.get(
    "/{event_id}/sessions/{session_id}/attendance-attachments",
    response_model=ApiResponse[list[EventSessionAttachmentRead]],
)
async def list_session_attendance_attachments(
    event_id: uuid.UUID,
    session_id: uuid.UUID,
    response: Response,
    actor: User = Depends(require_permission("registrations.read")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[EventSessionAttachmentRead]]:
    response.headers["Cache-Control"] = "no-store"
    event = await repo.get_event(session, event_id)
    if event is None or session_id not in {item.id for item in event.sessions}:
        raise HTTPException(404, "Event day not found")
    from app.modules.permissions.repositories import get_user_permission_codes

    if "events.read" not in await get_user_permission_codes(session, actor.id):
        raise HTTPException(403, "Missing required permission: events.read")
    is_admin, can_review = await service.event_visibility_context(session, actor.id)
    await service.require_event_visible(
        session,
        event,
        actor.id,
        is_admin=is_admin,
        can_review=can_review,
        read_only=True,
    )
    rows = await session.execute(
        select(EventSessionFile, File)
        .join(File, File.id == EventSessionFile.file_id)
        .where(
            EventSessionFile.event_session_id == session_id,
            File.status == FileStatus.READY,
            File.deleted_at.is_(None),
            File.purpose == GENERAL_PRIVATE_DOCUMENT,
            File.size_bytes.is_not(None),
        )
        .order_by(EventSessionFile.created_at.desc(), EventSessionFile.file_id)
    )
    result = [
        EventSessionAttachmentRead(
            file_id=file_row.id,
            original_filename=file_row.original_filename,
            mime_type=file_row.detected_mime_type or "application/octet-stream",
            size_bytes=file_row.size_bytes,
            uploaded_at=link.created_at,
        )
        for link, file_row in rows
        if file_row.size_bytes is not None
    ]
    return ApiResponse(message="Attendance files retrieved successfully", data=result)


@router.post(
    "/{event_id}/sessions/{session_id}/attendance-attachments",
    response_model=ApiResponse[EventSessionAttachmentRead],
    status_code=status.HTTP_201_CREATED,
)
async def attach_session_attendance_file(
    event_id: uuid.UUID,
    session_id: uuid.UUID,
    data: EventSessionAttachmentInput,
    response: Response,
    actor: User = Depends(require_permission("checkins.record")),
    session: AsyncSession = Depends(get_db),
    file_actor: FileActor = Depends(get_file_actor),
    files: FileService = Depends(get_file_service),
) -> ApiResponse[EventSessionAttachmentRead]:
    response.headers["Cache-Control"] = "no-store"
    event = await repo.get_event(session, event_id, lock=True)
    if event is None or session_id not in {item.id for item in event.sessions}:
        raise HTTPException(404, "Event day not found")
    await service.require_event_management_access(session, event, actor.id)
    service.require_records_not_finalized(event)
    locked_event_session = await session.scalar(
        select(EventSession)
        .where(EventSession.id == session_id, EventSession.event_id == event_id)
        .with_for_update()
    )
    if locked_event_session is None:
        raise HTTPException(404, "Event day not found")
    link = await session.get(EventSessionFile, (session_id, data.file_id))
    if link is None:
        attachment_count = await session.scalar(
            select(func.count())
            .select_from(EventSessionFile)
            .where(EventSessionFile.event_session_id == session_id)
        )
        if (attachment_count or 0) >= service.MAX_EVENT_SESSION_ATTENDANCE_FILES:
            raise HTTPException(
                409,
                "This event day already has the maximum of 10 attendance files",
            )
    file_row = await files.require_attachable_file(
        file_actor,
        data.file_id,
        allowed_purposes={GENERAL_PRIVATE_DOCUMENT},
    )
    if (
        file_row.detected_mime_type
        not in {"application/pdf", "image/jpeg", "image/png"}
        or not file_row.size_bytes
        or file_row.size_bytes > 10 * 1024 * 1024
    ):
        raise HTTPException(
            422, "Attendance evidence must be a PDF, PNG or JPEG up to 10 MB"
        )
    file_row = await files.promote_file(
        file_actor,
        data.file_id,
        allowed_purposes={GENERAL_PRIVATE_DOCUMENT},
    )
    assert file_row.detected_mime_type is not None and file_row.size_bytes is not None
    link = await session.get(EventSessionFile, (session_id, file_row.id))
    if link is None:
        link = EventSessionFile(
            event_session_id=session_id,
            file_id=file_row.id,
            uploaded_by_user_id=actor.id,
            created_at=datetime.now(UTC),
        )
        session.add(link)
        await capture(
            session,
            actor_user_id=actor.id,
            action="ATTENDANCE_FILE_ATTACHED",
            entity_type="event",
            entity_id=event.id,
            target={"name": event.title},
            changes={"session_id": str(session_id), "file_id": str(file_row.id)},
        )
        await session.commit()
    return ApiResponse(
        message="Attendance file attached successfully",
        data=EventSessionAttachmentRead(
            file_id=file_row.id,
            original_filename=file_row.original_filename,
            mime_type=file_row.detected_mime_type,
            size_bytes=file_row.size_bytes,
            uploaded_at=link.created_at,
        ),
    )


@router.delete(
    "/{event_id}/sessions/{session_id}/attendance-attachments/{file_id}",
    response_model=ApiResponse[bool],
)
async def remove_session_attendance_file(
    event_id: uuid.UUID,
    session_id: uuid.UUID,
    file_id: uuid.UUID,
    response: Response,
    actor: User = Depends(require_permission("checkins.record")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[bool]:
    response.headers["Cache-Control"] = "no-store"
    # Lock the event first, matching attach and finalize, so removal cannot race
    # with finalizing.
    event = await repo.get_event(session, event_id, lock=True)
    if event is None or session_id not in {item.id for item in event.sessions}:
        raise HTTPException(404, "Event day not found")
    await service.require_event_management_access(session, event, actor.id)
    service.require_records_not_finalized(event)
    await service.remove_event_session_attendance_file(
        session, session_id, file_id, event, actor.id
    )
    return ApiResponse(message="Attendance file removed from this event day", data=True)


@router.get(
    "/{event_id}/sessions/{session_id}/attendance-attachments/{file_id}/download-url",
    response_model=ApiResponse[DownloadResponse],
)
async def get_session_attendance_file_download_url(
    event_id: uuid.UUID,
    session_id: uuid.UUID,
    file_id: uuid.UUID,
    response: Response,
    actor: User = Depends(require_permission("registrations.read")),
    file_actor: FileActor = Depends(get_file_actor),
    files: FileService = Depends(get_file_service),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[DownloadResponse]:
    response.headers["Cache-Control"] = "no-store"
    event = await repo.get_event(session, event_id)
    is_attached = await session.scalar(
        select(EventSessionFile.event_session_id).where(
            EventSessionFile.event_session_id == session_id,
            EventSessionFile.file_id == file_id,
        )
    )
    if (
        event is None
        or session_id not in {item.id for item in event.sessions}
        or is_attached is None
    ):
        raise HTTPException(404, "Attendance file not found")
    from app.modules.permissions.repositories import get_user_permission_codes

    if "events.read" not in await get_user_permission_codes(session, actor.id):
        raise HTTPException(403, "Missing required permission: events.read")
    is_admin, can_review = await service.event_visibility_context(session, actor.id)
    await service.require_event_visible(
        session,
        event,
        actor.id,
        is_admin=is_admin,
        can_review=can_review,
        read_only=True,
    )

    async def is_session_attendance_file(file_row: File) -> bool:
        return (
            file_row.id == file_id
            and file_row.purpose == GENERAL_PRIVATE_DOCUMENT
            and file_row.deleted_at is None
        )

    return ApiResponse(
        message="Attendance file download link created successfully",
        data=await files.create_domain_download_url(
            file_id, actor=file_actor, authorize=is_session_attendance_file
        ),
    )


@router.get("/summary", response_model=ApiResponse[EventSummary])
async def event_summary(
    response: Response,
    actor: User = Depends(require_permission("events.read")),
    session: AsyncSession = Depends(get_db),
    scope: Literal["all", "mine"] = "all",
) -> ApiResponse[EventSummary]:
    response.headers["Cache-Control"] = "no-store"
    is_admin, can_review = await service.event_visibility_context(session, actor.id)
    return ApiResponse(
        message="Event summary retrieved successfully",
        data=await repo.summary(
            session,
            actor_id=actor.id,
            is_admin=is_admin,
            can_review=can_review,
            mine=scope == "mine",
        ),
    )


@router.get("/reports/summary", response_model=ApiResponse[EventReportSummary])
async def event_report_summary(
    response: Response,
    actor: User = Depends(require_permission("events.read")),
    session: AsyncSession = Depends(get_db),
    search: str | None = Query(default=None, max_length=255),
    scope: Literal["all", "mine"] = "all",
) -> ApiResponse[EventReportSummary]:
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        data=await service.event_report_summary(session, actor.id, search, scope)
    )


@router.get(
    "/reports",
    response_model=PaginatedApiResponse[EventReportListRead],
)
async def list_submitted_event_reports(
    response: Response,
    actor: User = Depends(require_permission("events.read")),
    session: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
    search: str | None = Query(default=None, max_length=255),
    event_status: Literal["OPEN", "FULL", "COMPLETED", "ARCHIVED"] | None = None,
    report_status: Literal[
        "NOT_SUBMITTED", "DRAFT", "SUBMITTED", "RETURNED", "APPROVED"
    ]
    | None = None,
    scope: Literal["all", "mine"] = "all",
) -> PaginatedApiResponse[EventReportListRead]:
    response.headers["Cache-Control"] = "no-store"
    data, meta = await service.list_event_reports(
        session, pagination, actor.id, search, event_status, report_status, scope
    )
    return PaginatedApiResponse(
        message="Event reports retrieved successfully",
        data=data,
        meta=meta,
    )


@router.get("", response_model=PaginatedApiResponse[EventRead])
async def list_events(
    response: Response,
    actor: User = Depends(require_permission("events.read")),
    session: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
    search: str | None = Query(default=None, max_length=255),
    status_filter: Literal[
        "DRAFT",
        "PENDING_APPROVAL",
        "OPEN",
        "FULL",
        "REJECTED",
        "COMPLETED",
        "CANCELLED",
        "ARCHIVED",
    ]
    | None = Query(default=None, alias="status"),
    approval_status: Literal["NOT_SUBMITTED", "PENDING", "APPROVED", "REJECTED"]
    | None = None,
    event_type_ids: list[uuid.UUID] | None = Query(default=None, max_length=50),
    focus_area_ids: list[uuid.UUID] | None = Query(default=None, max_length=30),
    sdg_ids: list[uuid.UUID] | None = Query(default=None, max_length=30),
    gnh_pillar_ids: list[uuid.UUID] | None = Query(default=None, max_length=30),
    participation_format: Literal["IN_PERSON", "VIRTUAL", "HYBRID"] | None = None,
    start_at_from: datetime | None = None,
    start_at_to: datetime | None = None,
    sort_by: Literal["start_at", "created_at"] = "start_at",
    sort_order: Literal["asc", "desc"] = "asc",
    scope: Literal["all", "mine"] = "all",
) -> PaginatedApiResponse[EventRead]:
    response.headers["Cache-Control"] = "no-store"
    if any(
        value is not None and (value.tzinfo is None or value.utcoffset() is None)
        for value in (start_at_from, start_at_to)
    ):
        raise HTTPException(422, "Date and time filters must include a time zone.")
    if (
        start_at_from is not None
        and start_at_to is not None
        and start_at_from > start_at_to
    ):
        raise HTTPException(422, "The start date/time range is invalid.")
    is_admin, can_review = await service.event_visibility_context(session, actor.id)
    events, meta = await repo.list_events(
        session,
        pagination,
        search=search,
        status=status_filter,
        approval_status=approval_status,
        event_type_ids=event_type_ids,
        focus_area_ids=focus_area_ids,
        sdg_ids=sdg_ids,
        gnh_pillar_ids=gnh_pillar_ids,
        participation_format=participation_format,
        start_at_from=start_at_from,
        start_at_to=start_at_to,
        sort_by=sort_by,
        sort_order=sort_order,
        actor_id=actor.id,
        is_admin=is_admin,
        can_review=can_review,
        mine=scope == "mine",
    )
    event_ids = [event.id for event in events]
    counts = await repo.participant_counts(session, event_ids)
    protected_ids = await service.protected_event_ids(session, event_ids)
    co_managed_ids = await repo.co_managed_event_ids(session, actor.id, event_ids)
    return PaginatedApiResponse(
        message="Events retrieved successfully",
        data=[
            service.event_read(
                event,
                registered_count=counts.get(event.id, (0, 0))[0],
                participated_count=counts.get(event.id, (0, 0))[1],
                has_protected_history=event.id in protected_ids,
                can_co_manage=event.id in co_managed_ids,
            )
            for event in events
        ],
        meta=meta,
    )


@router.post(
    "", response_model=ApiResponse[EventRead], status_code=status.HTTP_201_CREATED
)
async def create_event_draft(
    data: EventDraftCreateInput,
    response: Response,
    actor: User = Depends(require_permission("events.create")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventRead]:
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        message="Event draft created successfully",
        data=await service.create_draft(
            session, data, actor.id, draft_id=data.draft_id
        ),
    )


@router.post("/schedule-check", response_model=ApiResponse[bool])
async def check_event_schedule(
    data: EventScheduleCheck,
    response: Response,
    actor: FileActor = Depends(
        require_any_file_permission("events.create", "events.update")
    ),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[bool]:
    response.headers["Cache-Control"] = "no-store"
    actor.require("events.update" if data.event_id else "events.create")
    await service.preview_event_schedule(session, data, actor.user_id)
    return ApiResponse(data=True)


@router.get("/submission-policy", response_model=ApiResponse[EventSubmissionPolicy])
async def event_submission_policy(
    response: Response,
    actor: FileActor = Depends(
        require_any_file_permission("events.create", "events.update", "events.publish")
    ),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventSubmissionPolicy]:
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        message="Event submission policy retrieved successfully",
        data=await service.get_submission_policy(session, actor.user_id),
    )


@router.get("/settings", response_model=ApiResponse[EventSettingsRead])
async def get_event_settings(
    response: Response,
    _actor: User = Depends(require_permission("events.settings.read")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventSettingsRead]:
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        message="Event settings retrieved successfully",
        data=await event_settings.read_event_settings(session),
    )


@router.put("/settings", response_model=ApiResponse[EventSettingsRead])
async def update_event_settings(
    data: EventSettingsUpdate,
    response: Response,
    actor: User = Depends(require_permission("events.settings.update")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventSettingsRead]:
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        message="Event settings saved",
        data=await event_settings.update_event_settings(session, actor.id, data),
    )


@router.get("/calendar", response_model=ApiResponse[list[EventRead]])
async def event_calendar(
    response: Response,
    range_start: datetime = Query(),
    range_end: datetime = Query(),
    actor: User = Depends(require_permission("events.read")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[list[EventRead]]:
    response.headers["Cache-Control"] = "no-store"
    if (
        range_start.utcoffset() is None
        or range_end.utcoffset() is None
        or range_end <= range_start
        or range_end - range_start > timedelta(days=366)
    ):
        raise HTTPException(
            422,
            "Provide timezone-aware range_start and range_end no more than 366 days apart",
        )
    is_admin, can_review = await service.event_visibility_context(session, actor.id)
    events = await repo.list_calendar_events(
        session,
        range_start,
        range_end,
        actor_id=actor.id,
        is_admin=is_admin,
        can_review=can_review,
    )
    counts = await repo.participant_counts(session, [event.id for event in events])
    return ApiResponse(
        message="Calendar events retrieved successfully",
        data=[
            service.event_read(
                event,
                registered_count=counts.get(event.id, (0, 0))[0],
                participated_count=counts.get(event.id, (0, 0))[1],
            )
            for event in events
        ],
    )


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
    data, meta = await certificate_requests.review_queue(
        session, pagination, status_filter
    )
    return PaginatedApiResponse(data=data, meta=meta)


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
        data=await certificate_requests.review_details(session, request_id)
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
        data=await certificate_requests.decide_certificate_request(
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
        data=await certificate_requests.decide_certificate_request(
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
        data=await certificate_requests.retry_approved_issuance(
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
        data=await certificate_requests.event_certificate_requests(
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
        data=await certificate_requests.submit_certificate_request(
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
        data=await certificate_requests.issue_event_certificates_directly(
            session, event_id, actor.id, data.rationale, data.recipient_version
        )
    )


@router.get("/{event_id}", response_model=ApiResponse[EventRead])
async def get_event(
    event_id: uuid.UUID,
    response: Response,
    actor: User = Depends(require_permission("events.read")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventRead]:
    response.headers["Cache-Control"] = "no-store"
    event = await repo.get_event(session, event_id)
    if event is None:
        raise HTTPException(404, "Event not found")
    is_admin, can_review = await service.event_visibility_context(session, actor.id)
    if not await repo.can_review_report(session, actor.id, event_id):
        await service.require_event_visible(
            session,
            event,
            actor.id,
            is_admin=is_admin,
            can_review=can_review,
            read_only=True,
        )
    (
        registered_count,
        withdrawn_count,
        participated_count,
        absent_count,
        attendance_review_count,
        gender_counts,
    ) = await repo.participant_summary_counts(session, event.id)
    _, present_gender_counts = await repo.event_report_participant_counts(
        session, event.id
    )
    co_managed_ids = await repo.co_managed_event_ids(session, actor.id, [event.id])
    return ApiResponse(
        message="Event retrieved successfully",
        data=service.event_read(
            event,
            registered_count=registered_count,
            withdrawn_count=withdrawn_count,
            participated_count=participated_count,
            absent_count=absent_count,
            attendance_review_count=attendance_review_count,
            creator_credit_eligible=participated_count > 0
            and await creator_credit_eligible(session, event.id),
            gender_counts=gender_counts,
            present_gender_counts=present_gender_counts,
            feedback_questions_locked=await service.feedback_questions_locked(
                session, event.id
            ),
            can_co_manage=event.id in co_managed_ids,
        ),
    )


@router.get(
    "/{event_id}/report",
    response_model=ApiResponse[EventReportRead | None],
)
async def get_event_report(
    event_id: uuid.UUID,
    response: Response,
    actor: User = Depends(require_permission("events.read")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventReportRead | None]:
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        message="Event report retrieved successfully",
        data=await service.read_event_report(session, event_id, actor.id),
    )


@router.put(
    "/{event_id}/report",
    response_model=ApiResponse[EventReportRead],
)
async def save_event_report(
    event_id: uuid.UUID,
    data: EventReportInput,
    response: Response,
    actor: WorkflowActor = Depends(require_actor_permission("events.update")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventReportRead]:
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        message="Event report submitted successfully",
        data=await service.save_event_report(session, event_id, data, actor),
    )


@router.post("/{event_id}/report/revision", response_model=ApiResponse[EventReportRead])
async def revise_event_report(
    event_id: uuid.UUID,
    data: EventReportRevisionInput,
    response: Response,
    actor: WorkflowActor = Depends(require_actor_permission("events.update")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventReportRead]:
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        message="Report revision action saved",
        data=await service.revise_event_report(session, event_id, data, actor),
    )


@router.delete("/{event_id}/report", status_code=status.HTTP_204_NO_CONTENT)
async def delete_event_report_draft(
    event_id: uuid.UUID,
    actor: WorkflowActor = Depends(require_actor_permission("events.update")),
    session: AsyncSession = Depends(get_db),
) -> Response:
    await service.delete_event_report_draft(session, event_id, actor)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{event_id}/report/export")
async def export_event_report(
    event_id: uuid.UUID,
    actor: User = Depends(require_permission("events.read")),
    session: AsyncSession = Depends(get_db),
    file_format: Literal["docx"] = Query(default="docx", alias="format"),
) -> Response:
    # Reports are exported as the Y-VIA Word template; open it in Word or
    # Google Docs to save a PDF.
    filename, content = await service.export_event_report(session, event_id, actor.id)
    await record_access(
        session,
        actor.id,
        "EVENT_REPORT_EXPORTED",
        "event",
        event_id,
        {"format": file_format},
    )
    media_type = (
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )
    return Response(
        content=content,
        media_type=media_type,
        headers={
            "Cache-Control": "no-store",
            "Content-Disposition": f'attachment; filename="{filename}"',
        },
    )


@router.get(
    "/{event_id}/report/attachments/{file_id}/download-url",
    response_model=ApiResponse[DownloadResponse],
)
async def get_event_report_attachment_download_url(
    event_id: uuid.UUID,
    file_id: uuid.UUID,
    response: Response,
    user: User = Depends(require_permission("events.read")),
    actor: FileActor = Depends(get_file_actor),
    files: FileService = Depends(get_file_service),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[DownloadResponse]:
    response.headers["Cache-Control"] = "no-store"
    event = await repo.get_event(session, event_id)
    report = await repo.get_event_report(session, event_id)
    if (
        event is None
        or report is None
        or not any(
            link.file_id == file_id and link.file.deleted_at is None
            for link in report.attachments
        )
    ):
        raise HTTPException(404, "Event report attachment not found")
    is_admin, can_review = await service.event_visibility_context(session, user.id)
    if not await repo.can_review_report(session, user.id, event_id):
        await service.require_event_visible(
            session,
            event,
            user.id,
            is_admin=is_admin,
            can_review=can_review,
            read_only=True,
        )

    async def is_event_report_attachment(file: File) -> bool:
        return file.id == file_id and file.deleted_at is None

    return ApiResponse(
        message="Event report attachment download URL created successfully",
        data=await files.create_domain_download_url(
            file_id, actor=actor, authorize=is_event_report_attachment
        ),
    )
    counts = await repo.participant_counts(session, [event.id])
    registered_count, participated_count = counts.get(event.id, (0, 0))
    return ApiResponse(
        message="Event retrieved successfully",
        data=service.event_read(
            event,
            registered_count=registered_count,
            participated_count=participated_count,
        ),
    )


@router.get(
    "/{event_id}/attachments/{file_id}/download-url",
    response_model=ApiResponse[DownloadResponse],
)
async def get_event_attachment_download_url(
    event_id: uuid.UUID,
    file_id: uuid.UUID,
    response: Response,
    user: User = Depends(get_current_user),
    actor: FileActor = Depends(get_file_actor),
    files: FileService = Depends(get_file_service),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[DownloadResponse]:
    response.headers["Cache-Control"] = "no-store"
    event = await repo.get_event(session, event_id)
    is_attachment = event is not None and any(
        link.file_id == file_id and link.file.deleted_at is None
        for link in event.file_links
    )
    is_banner = (
        event is not None
        and event.banner_file_id == file_id
        and event.banner_image_file is not None
        and event.banner_image_file.deleted_at is None
    )
    if event is None or not (is_attachment or is_banner):
        raise HTTPException(404, "Event attachment not found")
    from app.modules.permissions.repositories import get_user_permission_codes

    permissions = await get_user_permission_codes(session, user.id)
    is_admin, can_review = await service.event_visibility_context(session, user.id)
    can_manage = "events.read" in permissions and (
        (is_admin and event.status != "DRAFT")
        or event.created_by_user_id == user.id
        or bool(await repo.co_managed_event_ids(session, user.id, [event.id]))
        or (can_review and event.status == "PENDING_APPROVAL")
    )
    if not can_manage:
        if "activities.read" not in permissions:
            raise HTTPException(404, "Event attachment not found")
        await service.require_volunteer_event_audience(session, event, user.id)

    async def is_event_attachment(file: File) -> bool:
        return file.id == file_id and file.deleted_at is None

    return ApiResponse(
        message="Event attachment download URL created successfully",
        data=await files.create_domain_download_url(
            file_id, actor=actor, authorize=is_event_attachment
        ),
    )


@router.get("/{event_id}/attendance-qr", response_model=ApiResponse[EventAttendanceQrs])
async def get_event_attendance_qrs(
    event_id: uuid.UUID,
    response: Response,
    actor: User = Depends(require_permission("events.read")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventAttendanceQrs]:
    response.headers["Cache-Control"] = "no-store"
    event = await repo.get_event(session, event_id)
    if event is None:
        raise HTTPException(404, "Event not found")
    is_admin, can_review = await service.event_visibility_context(session, actor.id)
    await service.require_event_visible(
        session,
        event,
        actor.id,
        is_admin=is_admin,
        can_review=can_review,
        read_only=True,
    )
    return ApiResponse(
        message="Event attendance QR codes retrieved successfully",
        data=await asyncio.to_thread(service.get_attendance_qrs, event),
    )


@router.post("/attendance/scan", response_model=ApiResponse[EventAttendanceScanRead])
async def scan_event_attendance(
    data: EventAttendanceScanInput,
    response: Response,
    actor: User = Depends(require_permission("activities.read")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventAttendanceScanRead]:
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        message="Event attendance recorded successfully",
        data=await service.scan_event_attendance(session, data, actor.id),
    )


@router.get(
    "/{event_id}/attendance/status",
    response_model=ApiResponse[EventAttendanceStatusRead],
)
async def my_event_attendance_status(
    event_id: uuid.UUID,
    response: Response,
    session_id: uuid.UUID | None = Query(default=None),
    actor: User = Depends(require_permission("activities.read")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventAttendanceStatusRead]:
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        message="Your event attendance status retrieved successfully",
        data=await service.get_my_event_attendance_status(
            session, event_id, session_id, actor.id
        ),
    )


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
    row = await certificate_issuance.volunteer_certificate(
        session, actor.id, event_id=event_id
    )
    return ApiResponse(
        message="Event participation certificate retrieved successfully",
        data=MyCertificateRead.model_validate(
            certificate_issuance.volunteer_certificate_read(row)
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
    row = await certificate_issuance.volunteer_certificate(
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
    row = await certificate_issuance.volunteer_certificate(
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
    await certificate_issuance.require_certificate_list_access(
        session, actor.id, event_id
    )
    rows, total = await certificate_issuance.list_certificates(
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
        meta=_page_meta(pagination, total),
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
    event = await repo.get_event(session, certificate.event_id)
    if event is None:
        raise HTTPException(404, "Event not found")
    await service.require_event_management_access(session, event, actor.id)
    matches = await certificate_issuance.verify_certificate_cid(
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
    await certificate_issuance.revoke_certificate(
        session, certificate_id, actor.id, data.reason
    )
    return ApiResponse(message="Certificate revoked successfully", data=None)


@router.put("/{event_id}", response_model=ApiResponse[EventRead])
async def update_event_draft(
    event_id: uuid.UUID,
    data: EventDraftInput,
    response: Response,
    actor: User = Depends(require_permission("events.update")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventRead]:
    response.headers["Cache-Control"] = "no-store"
    event = await service.update_draft(session, event_id, data, actor.id)
    return ApiResponse(
        message=(
            "Event changes submitted for approval"
            if event.change_request_pending
            else "Rejected event changes saved successfully"
            if event.status == "REJECTED"
            else "Event details updated successfully"
            if event.published_at is not None
            else "Event draft updated successfully"
        ),
        data=event,
    )


@router.post("/{event_id}/publish", response_model=ApiResponse[EventRead])
async def publish_event(
    event_id: uuid.UUID,
    response: Response,
    actor: User = Depends(require_permission("events.publish")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventRead]:
    response.headers["Cache-Control"] = "no-store"
    event = await service.publish_event(session, event_id, actor.id)
    message = (
        "Event submitted for approval"
        if event.status == "PENDING_APPROVAL"
        else "Event published successfully"
    )
    return ApiResponse(message=message, data=event)


@router.post("/{event_id}/unpublish", response_model=ApiResponse[EventRead])
async def unpublish_event(
    event_id: uuid.UUID,
    response: Response,
    actor: User = Depends(require_permission("events.publish")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventRead]:
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        message="Event unpublished successfully",
        data=await service.unpublish_event(session, event_id, actor.id),
    )


@router.post("/{event_id}/registration/close", response_model=ApiResponse[EventRead])
async def close_event_registration(
    event_id: uuid.UUID,
    response: Response,
    actor: User = Depends(require_permission("events.update")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventRead]:
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        message="Registration closed",
        data=await service.close_event_registration(session, event_id, actor.id),
    )


@router.post("/{event_id}/registration/reopen", response_model=ApiResponse[EventRead])
async def reopen_event_registration(
    event_id: uuid.UUID,
    response: Response,
    actor: User = Depends(require_permission("events.update")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventRead]:
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        message="Registration reopened",
        data=await service.reopen_event_registration(session, event_id, actor.id),
    )


@router.post("/{event_id}/review", response_model=ApiResponse[EventRead])
async def review_event(
    event_id: uuid.UUID,
    data: EventReviewInput,
    response: Response,
    actor: User = Depends(require_permission("events.approve")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventRead]:
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        message="Event review saved successfully",
        data=await service.review_event(session, event_id, data, actor.id),
    )


@router.post("/{event_id}/cancel", response_model=ApiResponse[EventRead])
async def cancel_event(
    event_id: uuid.UUID,
    data: EventCancelInput,
    response: Response,
    actor: User = Depends(require_permission("events.cancel")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventRead]:
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        message="Event cancelled successfully",
        data=await service.cancel_event(session, event_id, data, actor.id),
    )


@router.post("/{event_id}/archive", response_model=ApiResponse[EventRead])
async def archive_event(
    event_id: uuid.UUID,
    response: Response,
    actor: User = Depends(require_permission("events.archive")),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[EventRead]:
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse(
        message="Event records finalized",
        data=await service.archive_event(session, event_id, actor.id),
    )


@router.delete("/{event_id}", response_model=ApiResponse[None])
async def delete_event(
    event_id: uuid.UUID,
    response: Response,
    actor: User = Depends(require_permission("events.delete")),
    session: AsyncSession = Depends(get_db),
    drafts_only: bool = False,
) -> ApiResponse[None]:
    response.headers["Cache-Control"] = "no-store"
    await service.delete_event(session, event_id, actor.id, drafts_only=drafts_only)
    return ApiResponse(message="Event deleted successfully", data=None)
