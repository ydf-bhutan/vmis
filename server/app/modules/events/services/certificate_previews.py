import uuid
from datetime import UTC, datetime
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.modules.events.models import EventCertificateTemplateAsset
from app.modules.events.schemas import EventCertificateTemplateInput
from app.modules.events.schemas.certificate_facts import (
    CertificateDetails,
    CertificateFacts,
    CertificateSignatory,
)
from app.modules.events.services.certificate_designs import render_certificate
from app.modules.events.services.certificate_output import load_certificate_image
from app.modules.files.models import File
from app.modules.files.services.files import FileService


async def draft_signature_images(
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


def draft_html(
    data: EventCertificateTemplateInput, images: dict[uuid.UUID, tuple[str, str]]
) -> str:
    facts = _draft_facts(data, images)
    return render_certificate(
        facts,
        f"{get_settings().frontend_url.rstrip('/')}/verify/{facts.certificate_code}",
        {str(file_id): image for file_id, (image, _) in images.items()},
    )
