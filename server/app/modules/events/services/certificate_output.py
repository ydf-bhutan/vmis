"""Shared certificate asset authorization and PDF export."""

import asyncio
import base64

from fastapi import HTTPException, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.modules.events.schemas.event import EventCertificateRead
from app.modules.events.services.certificate_document import fill_certificate_docx
from app.modules.events.services.certificate_pdf import render_certificate_pdf
from app.modules.events.services.certificate_rendering import render_certificate_html
from app.modules.events.services.report_export import convert_event_report_docx_to_pdf
from app.modules.files.constants import FileStatus
from app.modules.files.models import File
from app.modules.files.services.files import FileService


async def certificate_layout_assets(
    session: AsyncSession, files: FileService, certificate: EventCertificateRead
) -> dict[str, str]:
    layout = certificate.layout_json
    if layout is None:
        return {}
    asset_ids = {
        element.file_id
        for element in layout.elements
        if element.type == "image" and element.file_id is not None
    }
    if not asset_ids:
        return {}
    rows = await session.scalars(select(File).where(File.id.in_(asset_ids)))
    files_by_id = {row.id: row for row in rows}
    assets: dict[str, str] = {}
    for file_id in asset_ids:
        file = files_by_id.get(file_id)
        if (
            file is None
            or file.status != FileStatus.READY
            or file.is_temporary
            or file.deleted_at is not None
            or file.purpose != "GENERAL_PRIVATE_IMAGE"
            or file.size_bytes is None
            or file.size_bytes <= 0
            or file.size_bytes > 5 * 1024 * 1024
            or file.detected_mime_type not in {"image/png", "image/jpeg"}
            or file.etag is None
        ):
            raise HTTPException(503, "A certificate image is unavailable")
        info = await files.storage.head_object(file.bucket, file.object_key)
        if (
            info.size_bytes != file.size_bytes
            or info.etag != file.etag
            or info.metadata.get("file-id") != str(file.id)
        ):
            raise HTTPException(503, "A certificate image failed integrity checks")
        await files.ensure_clean_for_read(file, info)
        content = await files.storage.get_object_range(
            file.bucket, file.object_key, file.size_bytes, etag=file.etag
        )
        if len(content) != file.size_bytes:
            raise HTTPException(503, "A certificate image is incomplete")
        encoded = base64.b64encode(content).decode("ascii")
        assets[str(file.id)] = f"data:{file.detected_mime_type};base64,{encoded}"
    return assets


async def build_certificate_pdf(
    session: AsyncSession, files: FileService, certificate: EventCertificateRead
) -> bytes:
    if (
        certificate.document_template_format == "DOCX"
        and certificate.document_template_data
    ):
        docx = fill_certificate_docx(certificate, certificate.document_template_data)
        return await asyncio.to_thread(
            convert_event_report_docx_to_pdf, docx, get_settings().libreoffice_path
        )
    document = render_certificate_html(
        certificate,
        await certificate_layout_assets(session, files, certificate),
        template_html=certificate.html_template,
    )
    return await render_certificate_pdf(
        document, landscape=certificate.orientation == "LANDSCAPE"
    )


async def certificate_pdf_response(
    session: AsyncSession,
    files: FileService,
    certificate: EventCertificateRead,
    *,
    inline: bool,
) -> Response:
    try:
        pdf = await build_certificate_pdf(session, files, certificate)
    except Exception as error:
        detail = (
            "DOCX certificate conversion is unavailable. Install LibreOffice on the API host or set LIBREOFFICE_PATH."
            if certificate.document_template_format == "DOCX"
            else "Certificate PDF rendering is unavailable. Check the API host's Chromium installation and logs."
        )
        raise HTTPException(
            status_code=503,
            detail=detail,
        ) from error
    filename = f"VMIS-Certificate-{certificate.certificate_number}.pdf"
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={
            "Cache-Control": "no-store",
            "Content-Disposition": (
                f'{"inline" if inline else "attachment"}; filename="{filename}"'
            ),
        },
    )
