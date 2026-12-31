import uuid

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import load_only

from app.modules.audit.services.capture import capture
from app.modules.events.models import (
    Event,
    EventCertificate,
    EventCertificateRequest,
    EventCertificateTemplateAsset,
    EventCertificateTemplateVersion,
)
from app.modules.events.schemas import (
    EventCertificateTemplateInput,
    EventCertificateTemplateRead,
)
from app.modules.events.schemas.certificate_facts import INTRO as CERTIFICATE_INTRO
from app.modules.events.schemas.certificate_facts import ISSUER as CERTIFICATE_ISSUER
from app.modules.events.services.certificate_facts import strip_placeholders
from app.modules.events.services.certificate_output import load_certificate_image
from app.modules.files.constants import GENERAL_PRIVATE_IMAGE
from app.modules.files.policies.access import FileActor
from app.modules.files.services.files import FileService


async def signature_digests(
    data: EventCertificateTemplateInput,
    file_actor: FileActor,
    files: FileService,
    session: AsyncSession,
) -> dict[uuid.UUID, str]:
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
    return digests


_TEMPLATE_LIST_COLUMNS = (
    EventCertificateTemplateVersion.id,
    EventCertificateTemplateVersion.version,
    EventCertificateTemplateVersion.kind,
    EventCertificateTemplateVersion.template_name,
    EventCertificateTemplateVersion.design,
    EventCertificateTemplateVersion.schema_version,
    EventCertificateTemplateVersion.certificate_title,
    EventCertificateTemplateVersion.participation_text,
    EventCertificateTemplateVersion.show_event_date,
    EventCertificateTemplateVersion.show_event_type,
    EventCertificateTemplateVersion.show_hours,
    EventCertificateTemplateVersion.signature_blocks,
    EventCertificateTemplateVersion.is_active,
    EventCertificateTemplateVersion.created_at,
)


def _certificate_template_read(
    template: EventCertificateTemplateVersion, *, in_use: bool = False
) -> EventCertificateTemplateRead:
    legacy = template.schema_version != 2
    # Older templates used merge fields such as {{volunteer_cid}}, which the
    # fixed designs never fill in; drop them so a copy can be saved as is.
    statement = strip_placeholders(template.participation_text or "")
    return EventCertificateTemplateRead.model_validate(
        {
            "id": template.id,
            "version": template.version,
            "kind": template.kind,
            "template_name": template.template_name,
            "design": None if legacy else template.design,
            "title": template.certificate_title,
            "statement": statement[:197] + "…" if len(statement) > 200 else statement,
            "show_event_date": template.show_event_date,
            "show_event_type": template.show_event_type,
            "show_hours": template.show_hours,
            "signatories": [
                {
                    "name": block.get("name", "").strip(),
                    "title": block.get("title", ""),
                    "file_id": None if legacy else block.get("file_id"),
                }
                for block in template.signature_blocks or []
                if block.get("name", "").strip()
            ],
            "is_legacy": legacy,
            "is_active": template.is_active,
            "is_in_use": in_use,
            "created_at": template.created_at,
        }
    )


async def list_certificate_templates(
    db: AsyncSession,
) -> list[EventCertificateTemplateRead]:
    # Summaries only: legacy versions can hold large inline images and documents.
    rows = await db.scalars(
        select(EventCertificateTemplateVersion)
        .options(load_only(*_TEMPLATE_LIST_COLUMNS))
        .order_by(EventCertificateTemplateVersion.version.desc())
    )
    templates = list(rows)
    referenced_ids = set(
        await db.scalars(
            select(Event.certificate_template_version_id)
            .where(Event.certificate_template_version_id.is_not(None))
            .union(
                select(EventCertificate.template_version_id),
                select(EventCertificateRequest.template_version_id).where(
                    EventCertificateRequest.template_version_id.is_not(None)
                ),
            ),
        )
    )
    return [
        _certificate_template_read(template, in_use=template.id in referenced_ids)
        for template in templates
    ]


async def get_certificate_template(
    db: AsyncSession, template_id: uuid.UUID
) -> EventCertificateTemplateVersion:
    template = await db.scalar(
        select(EventCertificateTemplateVersion)
        .options(load_only(*_TEMPLATE_LIST_COLUMNS))
        .where(EventCertificateTemplateVersion.id == template_id)
    )
    if template is None:
        raise HTTPException(404, "Certificate template version not found")
    return template


async def active_template_for_preview(
    db: AsyncSession, kind: str = "EVENT"
) -> EventCertificateTemplateVersion:
    template = await db.scalar(
        select(EventCertificateTemplateVersion)
        .options(load_only(*_TEMPLATE_LIST_COLUMNS))
        .where(
            EventCertificateTemplateVersion.is_active.is_(True),
            EventCertificateTemplateVersion.kind == kind,
        )
    )
    if template is None or template.schema_version != 2:
        raise HTTPException(404, "No active certificate template is available")
    return template


async def create_certificate_template_version(
    db: AsyncSession,
    data: EventCertificateTemplateInput,
    actor_id: uuid.UUID,
    image_digests: dict[uuid.UUID, str],
) -> EventCertificateTemplateRead:
    await _lock_certificate_templates(db)
    latest = await db.scalar(select(func.max(EventCertificateTemplateVersion.version)))
    signatories = []
    for signatory in data.signatories:
        block = {"name": signatory.name, "title": signatory.title}
        if signatory.file_id is not None:
            block["file_id"] = str(signatory.file_id)
            block["sha256"] = image_digests[signatory.file_id]
        signatories.append(block)
    template = EventCertificateTemplateVersion(
        version=(latest or 0) + 1,
        schema_version=2,
        kind=data.kind,
        design=data.design,
        template_name=data.template_name,
        # Fixed branding columns kept for the schema; the design supplies these.
        brand_label=CERTIFICATE_ISSUER,
        intro_text=CERTIFICATE_INTRO,
        accent_color="#C2410C",
        text_color="#29231D",
        font_family="SERIF",
        orientation="LANDSCAPE",
        certificate_title=data.title,
        participation_text=data.statement,
        signature_blocks=signatories,
        show_event_date=data.show_event_date,
        show_event_type=data.show_event_type,
        show_hours=data.show_hours,
        show_certificate_number=True,
        is_active=False,
        created_by_user_id=actor_id,
        assets=[
            EventCertificateTemplateAsset(file_id=file_id)
            for file_id in sorted(image_digests)
        ],
    )
    db.add(template)
    try:
        await db.flush()
        await capture(
            db,
            actor_user_id=actor_id,
            action="CERTIFICATE_TEMPLATE_CREATED",
            entity_type="event_certificate_template",
            entity_id=template.id,
            target={"name": f"Certificate template v{template.version}"},
            changes={"version": template.version, "is_active": template.is_active},
        )
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            409, "Another template version was saved. Refresh and try again."
        ) from None
    await db.refresh(template)
    return _certificate_template_read(template)


async def activate_certificate_template_version(
    db: AsyncSession, template_id: uuid.UUID, actor_id: uuid.UUID
) -> EventCertificateTemplateRead:
    await _lock_certificate_templates(db)
    template = await db.get(
        EventCertificateTemplateVersion,
        template_id,
        with_for_update=True,
        options=[load_only(*_TEMPLATE_LIST_COLUMNS)],
    )
    if template is None:
        raise HTTPException(404, "Certificate template version not found")
    if template.schema_version != 2:
        raise HTTPException(
            422,
            "Older template versions are kept for issued certificates only. Save a new version to use it.",
        )
    if not template.is_active:
        active_templates = await db.scalars(
            select(EventCertificateTemplateVersion)
            .options(load_only(*_TEMPLATE_LIST_COLUMNS))
            .where(
                EventCertificateTemplateVersion.is_active.is_(True),
                EventCertificateTemplateVersion.kind == template.kind,
            )
            .with_for_update()
        )
        for active in active_templates:
            active.is_active = False
        await db.flush()
        template.is_active = True
        await capture(
            db,
            actor_user_id=actor_id,
            action="CERTIFICATE_TEMPLATE_ACTIVATED",
            entity_type="event_certificate_template",
            entity_id=template.id,
            target={"name": f"Certificate template v{template.version}"},
            changes={"version": template.version, "is_active": template.is_active},
        )
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            409, "Another template was activated. Refresh and try again."
        ) from None
    await db.refresh(template)
    return _certificate_template_read(template)


async def delete_certificate_template_version(
    db: AsyncSession, template_id: uuid.UUID, actor_id: uuid.UUID
) -> None:
    await _lock_certificate_templates(db)
    template = await db.get(
        EventCertificateTemplateVersion, template_id, with_for_update=True
    )
    if template is None:
        raise HTTPException(404, "Certificate template version not found")
    if template.is_active:
        raise HTTPException(
            409, "The template in use for new certificates cannot be deleted"
        )
    in_use = await db.scalar(
        select(Event.id)
        .where(Event.certificate_template_version_id == template_id)
        .union(
            select(EventCertificate.id).where(
                EventCertificate.template_version_id == template_id
            ),
            select(EventCertificateRequest.id).where(
                EventCertificateRequest.template_version_id == template_id
            ),
        )
        .limit(1)
    )
    if in_use is not None:
        raise HTTPException(
            409, "This version is used by issued certificates and cannot be deleted."
        )
    await capture(
        db,
        actor_user_id=actor_id,
        action="CERTIFICATE_TEMPLATE_DELETED",
        entity_type="event_certificate_template",
        entity_id=template.id,
        target={"name": f"Certificate template v{template.version}"},
        changes={"version": template.version, "is_active": template.is_active},
    )
    await db.delete(template)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            409, "This version is already in use and cannot be deleted."
        ) from None


async def _lock_certificate_templates(db: AsyncSession) -> None:
    # One database transaction lock serializes version allocation and activation
    # across API processes, including when no version exists yet.
    await db.execute(select(func.pg_advisory_xact_lock(0x564D495343455254)))
