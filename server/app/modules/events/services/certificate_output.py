"""Certificate images, stored PDFs and the legacy rendering path."""

import asyncio
import base64
import hashlib
import uuid
from decimal import Decimal
from io import BytesIO

from fastapi import HTTPException, Response
from PIL import Image, ImageChops, UnidentifiedImageError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.events.models import EventCertificate, EventCertificateDocument
from app.modules.events.schemas.certificate import EventCertificateRead
from app.modules.events.schemas.certificate_facts import (
    CertificateDetails,
    CertificateFacts,
    CertificateSignatory,
)
from app.modules.events.services.certificate_designs import (
    DEFAULT_TEXT,
    render_certificate,
)
from app.modules.events.services.certificate_facts import strip_placeholders
from app.modules.events.services.certificate_pdf import render_certificate_pdf
from app.modules.events.services.certificate_records import certificate_summary
from app.modules.events.services.certificate_signatures import verification_url
from app.modules.files.constants import GENERAL_PRIVATE_IMAGE, FileStatus
from app.modules.files.models import File
from app.modules.files.services.files import FileService

MAX_IMAGE_BYTES = 5 * 1024 * 1024
MAX_PDF_BYTES = 5 * 1024 * 1024
# Signatures are fitted into a fixed box on the certificate; this caps the
# trimmed image so a huge scan does not bloat every PDF.
_SIGNATURE_MAX = (1200, 400)


def prepare_signature(content: bytes) -> bytes | None:
    """Trim a signature's blank margins and make its paper background clear.

    Near-white pixels fade to transparent, so a JPEG scan sits cleanly on
    cream or patterned designs; the crop around the ink means a small
    signature on a large canvas is scaled up to fill the signature box.
    Returns PNG bytes, or None if the image cannot be read or has no ink.
    """
    try:
        with Image.open(BytesIO(content)) as source:
            source.load()
            image = source.convert("RGBA")
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        return None
    luminance = image.convert("L")
    # 0-210 is ink, 250+ is paper, with a soft ramp in between for edges.
    ink = luminance.point(
        lambda v: 255 if v <= 210 else 0 if v >= 250 else (250 - v) * 255 // 40
    )
    alpha = ImageChops.multiply(image.getchannel("A"), ink)
    box = alpha.point(lambda a: 255 if a > 24 else 0).getbbox()
    if box is None:
        return None
    image.putalpha(alpha)
    left, top, right, bottom = box
    pad = max(2, round(max(right - left, bottom - top) * 0.04))
    image = image.crop(
        (
            max(0, left - pad),
            max(0, top - pad),
            min(image.width, right + pad),
            min(image.height, bottom + pad),
        )
    )
    image.thumbnail(_SIGNATURE_MAX)
    output = BytesIO()
    image.save(output, format="PNG", optimize=True)
    return output.getvalue()


async def load_certificate_image(
    session: AsyncSession,
    files: FileService,
    file_id: uuid.UUID,
    *,
    expected_sha256: str | None = None,
    signature: bool = False,
) -> tuple[str, str]:
    """Return a verified private PNG/JPEG as a data URI and its SHA-256.

    With ``signature``, the image is trimmed and its background cleared for
    the certificate; the digest always describes the stored original.
    """
    file = await session.get(File, file_id)
    if (
        file is None
        or file.status != FileStatus.READY
        or file.deleted_at is not None
        or file.purpose != GENERAL_PRIVATE_IMAGE
        or file.size_bytes is None
        or file.size_bytes <= 0
        or file.size_bytes > MAX_IMAGE_BYTES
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
    digest = hashlib.sha256(content).hexdigest()
    if expected_sha256 is not None and digest != expected_sha256:
        raise HTTPException(503, "A certificate image changed after it was approved")
    mime = file.detected_mime_type
    if signature:
        prepared = await asyncio.to_thread(prepare_signature, content)
        if prepared is not None:
            content, mime = prepared, "image/png"
    encoded = base64.b64encode(content).decode("ascii")
    return f"data:{mime};base64,{encoded}", digest


async def signature_images(
    session: AsyncSession, files: FileService, facts: CertificateFacts
) -> dict[str, str]:
    images: dict[str, str] = {}
    for signatory in facts.signatories:
        if not signatory.file_id:
            continue
        images[signatory.file_id], _ = await load_certificate_image(
            session,
            files,
            uuid.UUID(signatory.file_id),
            expected_sha256=signatory.sha256,
            signature=True,
        )
    return images


async def certificate_html(
    session: AsyncSession, files: FileService, facts: CertificateFacts
) -> str:
    return render_certificate(
        facts,
        verification_url(facts.certificate_code),
        await signature_images(session, files, facts),
    )


# Legacy (schema 1) certificates ------------------------------------------


async def certificate_layout_assets(
    session: AsyncSession, files: FileService, certificate: EventCertificateRead
) -> dict[str, str]:
    layout = certificate.layout_json
    if layout is None:
        return {}
    assets: dict[str, str] = {}
    for element in layout.elements:
        if element.type == "image" and element.file_id is not None:
            key = str(element.file_id)
            if key not in assets:
                assets[key], _ = await load_certificate_image(
                    session, files, element.file_id
                )
    return assets


def legacy_certificate_facts(row: EventCertificate) -> CertificateFacts:
    """Facts for drawing an old certificate with a current design.

    Uses the same details the verification page shows, so the picture and the
    signed record agree. The facts are not re-signed: verification still
    checks the original snapshot.
    """
    summary = certificate_summary(row)
    kind = summary["kind"]
    hours = summary["verified_hours"]
    dated = summary["event_start"] is not None
    statement = strip_placeholders(row.snapshot.get("participation_text") or "")
    return CertificateFacts(
        certificate_code=row.certificate_code,
        kind=kind,
        recipient_name=summary["recipient_name"],
        title=summary["title"],
        statement=statement[:200] or DEFAULT_TEXT[kind]["statement"],
        event_title=summary["event_title"],
        badge_name=summary["badge_name"],
        event_start=summary["event_start"],
        event_end=summary["event_end"],
        timezone_name=summary["timezone_name"],
        verified_hours=Decimal(str(hours or 0)),
        issued_at=row.issued_at,
        signatories=[
            CertificateSignatory(name=item["name"][:80], title=item["title"][:80])
            for item in summary["signatories"][:2]
        ],
        details=CertificateDetails(
            event_date=dated, hours=hours is not None, event_type=False
        ),
    )


def legacy_certificate_read(row: EventCertificate) -> EventCertificateRead:
    """The v1 snapshot, shown with the readable code instead of the raw ID."""
    return EventCertificateRead.model_validate(
        {
            **row.snapshot,
            "certificate_number": row.certificate_code,
            "volunteer_hours": Decimal(str(row.snapshot.get("volunteer_hours") or 0)),
            "issued_at": row.issued_at,
            "verification_url": verification_url(row.certificate_code),
        }
    )


async def _legacy_pdf(
    session: AsyncSession, files: FileService, row: EventCertificate
) -> bytes:
    # Imported here: the legacy renderer is only needed for old certificates.
    from app.modules.events.services.certificate_rendering import (
        render_certificate_html,
    )

    certificate = legacy_certificate_read(row)
    if certificate.document_template_format == "DOCX":
        # Word templates needed an office suite to print; draw these with the
        # Classic design from the same signed details instead.
        return await render_certificate_pdf(
            render_certificate(
                legacy_certificate_facts(row), verification_url(row.certificate_code)
            ),
            landscape=True,
        )
    document = render_certificate_html(
        certificate,
        await certificate_layout_assets(session, files, certificate),
        template_html=certificate.html_template,
    )
    return await render_certificate_pdf(
        document, landscape=certificate.orientation == "LANDSCAPE"
    )


# Stored PDFs --------------------------------------------------------------


def _checked_pdf(pdf: bytes) -> bytes:
    if not pdf.startswith(b"%PDF-") or not 0 < len(pdf) <= MAX_PDF_BYTES:
        raise ValueError("Invalid certificate PDF output")
    return pdf


async def save_certificate_pdf(
    session: AsyncSession, certificate_id: uuid.UUID, pdf: bytes
) -> EventCertificate | None:
    """Store a rendered PDF once. Returns the row if this call stored it.

    The caller commits. The row is locked so a concurrent writer either stores
    the same document first or sees this one.
    """
    _checked_pdf(pdf)
    row = await session.get(
        EventCertificate, certificate_id, with_for_update=True, populate_existing=True
    )
    if row is None or row.pdf_status == "READY":
        return None
    digest = hashlib.sha256(pdf).hexdigest()
    session.add(
        EventCertificateDocument(
            certificate_id=row.id, content=pdf, sha256=digest, size_bytes=len(pdf)
        )
    )
    row.pdf_status = "READY"
    row.pdf_sha256 = digest
    row.pdf_retry_at = None
    await session.flush()
    return row


async def certificate_pdf(
    session: AsyncSession, files: FileService, row: EventCertificate
) -> bytes:
    """Return the stored PDF, rendering and storing a legacy one on first use."""
    if row.pdf_status == "READY":
        document = await session.get(EventCertificateDocument, row.id)
        if document is None or hashlib.sha256(document.content).hexdigest() != (
            row.pdf_sha256
        ):
            raise HTTPException(503, "The stored certificate failed integrity checks")
        return document.content
    if row.pdf_status != "LEGACY":
        raise HTTPException(404, "This certificate is still being prepared")
    certificate_id = row.id
    try:
        pdf = _checked_pdf(await _legacy_pdf(session, files, row))
    except HTTPException:
        raise
    except Exception as error:
        raise HTTPException(
            503,
            "This certificate could not be prepared right now. Try again shortly.",
        ) from error
    try:
        await save_certificate_pdf(session, certificate_id, pdf)
        await session.commit()
    except IntegrityError:
        await session.rollback()
    stored = await session.scalar(
        select(EventCertificateDocument).where(
            EventCertificateDocument.certificate_id == certificate_id
        )
    )
    return stored.content if stored is not None else pdf


def certificate_pdf_response(pdf: bytes, code: str, *, inline: bool) -> Response:
    filename = f"Certificate-{code}.pdf"
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={
            "Cache-Control": "private, no-store",
            "Content-Disposition": (
                f'{"inline" if inline else "attachment"}; filename="{filename}"'
            ),
            "X-Content-Type-Options": "nosniff",
        },
    )
