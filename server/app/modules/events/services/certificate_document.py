"""Replace VMIS placeholders in uploaded DOCX certificate templates."""

from __future__ import annotations

import base64
import re
import zipfile
from io import BytesIO
from xml.sax.saxutils import escape

from app.modules.events.schemas.event import EventCertificateRead
from app.modules.events.services.certificate_rendering import (
    _event_date,
    _masked_cid,
)

_TOKEN = re.compile(r"\{\{\s*([a-z][a-z0-9_]*)\s*\}\}")


def fill_certificate_docx(
    certificate: EventCertificateRead, template_data: str
) -> bytes:
    """Fill text tokens in DOCX XML while preserving the uploaded document layout."""
    content = base64.b64decode(template_data, validate=True)
    values = {
        "participant_name": certificate.volunteer_name,
        "volunteer_cid": _masked_cid(certificate.volunteer_cid),
        "volunteer_hours": str(certificate.volunteer_hours),
        "event_name": certificate.event_title,
        "event_date": _event_date(
            certificate.event_start_at, certificate.timezone_name
        ),
        "event_type": certificate.event_type_name,
        "certificate_number": certificate.certificate_number,
        "organization_name": certificate.organization_name or "",
        "signer_name": certificate.signature_blocks[0].get("name", "")
        if certificate.signature_blocks
        else "",
        "signer_title": certificate.signature_blocks[0].get("title", "")
        if certificate.signature_blocks
        else "",
        "issue_date": _event_date(certificate.issued_at, certificate.timezone_name),
        "verification_url": certificate.verification_url or "",
    }
    output = BytesIO()
    try:
        with (
            zipfile.ZipFile(BytesIO(content)) as source,
            zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as target,
        ):
            for entry in source.infolist():
                if entry.is_dir():
                    continue
                if entry.file_size > 30 * 1024 * 1024:
                    raise ValueError("DOCX template contents exceed the safe limit")
                data = source.read(entry.filename)
                if entry.filename.startswith("word/") and entry.filename.endswith(
                    ".xml"
                ):
                    text = data.decode("utf-8")
                    text = _TOKEN.sub(
                        lambda match: escape(values.get(match.group(1), "")),
                        text,
                    )
                    data = text.encode("utf-8")
                target.writestr(entry, data)
    except (UnicodeDecodeError, zipfile.BadZipFile) as error:
        raise ValueError("The uploaded certificate is not a valid DOCX file") from error
    return output.getvalue()
