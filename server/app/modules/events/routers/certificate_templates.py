import base64
import uuid

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.events.models import EventCertificateTemplateAsset
from app.modules.events.routers.common import pdf_response
from app.modules.events.schemas import (
    CertificatePreviewRead,
    EventCertificateTemplateInput,
    EventCertificateTemplateRead,
)
from app.modules.events.services import (
    certificate_templates as certificate_templates_service,
)
from app.modules.events.services.certificate_output import load_certificate_image
from app.modules.events.services.certificate_pdf import render_certificate_pdf
from app.modules.events.services.certificate_previews import (
    draft_html,
    draft_signature_images,
)
from app.modules.events.services.certificate_templates import signature_digests
from app.modules.files.policies.access import FileActor
from app.modules.files.routers.dependencies import (
    get_file_actor,
    get_file_service,
    require_any_file_permission,
)
from app.modules.files.services.files import FileService
from app.modules.permissions.services import require_permission
from app.modules.users.models import User
from app.shared import ApiResponse

router = APIRouter(prefix="/api/v1/events", tags=["events"])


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
        data=await certificate_templates_service.list_certificate_templates(session),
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
    images = await draft_signature_images(session, files, actor.id, data)
    return ApiResponse(
        message="Certificate preview generated",
        data=CertificatePreviewRead(html=draft_html(data, images)),
    )


@router.post("/certificate-templates/preview/pdf")
async def preview_certificate_template_pdf(
    data: EventCertificateTemplateInput,
    actor: User = Depends(require_permission("certificate_templates.create")),
    files: FileService = Depends(get_file_service),
    session: AsyncSession = Depends(get_db),
) -> Response:
    images = await draft_signature_images(session, files, actor.id, data)
    document = draft_html(data, images)
    await session.rollback()
    try:
        pdf = await render_certificate_pdf(document, landscape=True)
    except Exception as error:
        raise HTTPException(
            503,
            "Certificate preview is unavailable. Check the API host's Chromium installation.",
        ) from error
    return pdf_response(pdf, "Certificate-sample.pdf")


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
    template = await certificate_templates_service.active_template_for_preview(
        session, "EVENT"
    )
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
    document = draft_html(data, images)
    await session.rollback()
    try:
        pdf = await render_certificate_pdf(document, landscape=True)
    except Exception as error:
        raise HTTPException(
            503,
            "Certificate preview is unavailable. Check the API host's Chromium installation.",
        ) from error
    return pdf_response(pdf, "Active-certificate-sample.pdf")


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
    digests = await signature_digests(data, file_actor, files, session)
    return ApiResponse(
        message="Certificate template version saved successfully",
        data=await certificate_templates_service.create_certificate_template_version(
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
        data=await certificate_templates_service.activate_certificate_template_version(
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
    await certificate_templates_service.delete_certificate_template_version(
        session, template_id, actor.id
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
