"""Organizer-controlled, idempotent event certificate issuance."""

import hashlib
import hmac
import uuid
from datetime import UTC, datetime
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.modules.events.models import (
    Event,
    EventCertificate,
    EventCertificateTemplateVersion,
    EventRegistration,
)
from app.modules.events.schemas.event import EventCertificateRead
from app.modules.events.services.certificate_signing import (
    canonical_payload,
    sign_payload,
    trusted_key_ids,
    verify_payload,
)
from app.modules.events.services.events import (
    _flag_missing_checkouts_for_review,
    _lock_certificate_templates,
    require_event_management_access,
)
from app.modules.service_hours.models import ServiceHourRecord
from app.modules.users.models import User


def _name(registration: EventRegistration) -> str:
    profile = registration.volunteer.profile
    return (
        profile.full_name
        if profile and profile.full_name
        else " ".join(
            part
            for part in (
                profile.first_name if profile else None,
                profile.last_name if profile else None,
            )
            if part
        )
        or registration.volunteer.email
    )


def _masked_cid(cid: str | None) -> str | None:
    digits = "".join(character for character in (cid or "") if character.isdigit())
    if len(digits) < 7:
        return None
    return f"{digits[:3]}{'*' * (len(digits) - 7)}{digits[-4:]}"


def _normalized_cid(cid: str | None) -> str:
    return "".join(character for character in (cid or "") if character.isdigit())


def _cid_digest(cid: str | None) -> str:
    return hmac.new(
        get_settings().jwt_secret_key.encode("utf-8"),
        _normalized_cid(cid).encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


async def issue_event_certificates(
    db: AsyncSession, event_id: uuid.UUID, actor_id: uuid.UUID
) -> list[EventCertificateRead]:
    event = await db.scalar(
        select(Event)
        .where(Event.id == event_id)
        .options(selectinload(Event.event_type))
        .with_for_update()
    )
    if event is None:
        raise HTTPException(404, "Event not found")
    await require_event_management_access(db, event, actor_id)
    now = datetime.now(UTC)
    effective_status = event.status
    if effective_status == "OPEN" and event.end_at and event.end_at <= now:
        effective_status = "COMPLETED"
    if (
        effective_status not in {"COMPLETED", "ARCHIVED"}
        or event.cancelled_at is not None
    ):
        raise HTTPException(
            409, "Certificates can be issued after the event is completed"
        )
    if not event.certificate_release_enabled:
        raise HTTPException(409, "Certificate release is disabled for this event")

    await _flag_missing_checkouts_for_review(db, event.id)
    event = await db.scalar(
        select(Event)
        .where(Event.id == event_id)
        .options(selectinload(Event.event_type))
        .with_for_update()
    )
    if event is None:
        raise HTTPException(404, "Event not found")
    await require_event_management_access(db, event, actor_id)
    now = datetime.now(UTC)
    effective_status = event.status
    if effective_status == "OPEN" and event.end_at and event.end_at <= now:
        effective_status = "COMPLETED"
    if (
        effective_status not in {"COMPLETED", "ARCHIVED"}
        or event.cancelled_at is not None
    ):
        raise HTTPException(
            409, "Certificates can be issued after the event is completed"
        )
    if not event.certificate_release_enabled:
        raise HTTPException(409, "Certificate release is disabled for this event")

    existing = set(
        (
            await db.scalars(
                select(EventCertificate.registration_id).where(
                    EventCertificate.event_id == event.id
                )
            )
        ).all()
    )
    registrations = list(
        (
            await db.scalars(
                select(EventRegistration)
                .where(
                    EventRegistration.event_id == event.id,
                    EventRegistration.status == "REGISTERED",
                    EventRegistration.attendance_status == "PRESENT",
                    EventRegistration.attendance_review_required.is_(False),
                )
                .options(
                    selectinload(EventRegistration.volunteer).selectinload(User.profile)
                )
                .order_by(EventRegistration.id)
                .with_for_update()
            )
        ).all()
    )
    # Serialize selection with activation so every new issuance uses the
    # administrator's active version, even when this event was issued before.
    await _lock_certificate_templates(db)
    template = await db.scalar(
        select(EventCertificateTemplateVersion)
        .where(EventCertificateTemplateVersion.is_active.is_(True))
        .with_for_update()
    )
    if template is None:
        raise HTTPException(503, "Certificate template is not configured")
    if template.html_template is not None:
        raise HTTPException(
            422,
            "The active certificate template uses unsupported HTML. Activate a DOCX, PNG, or JPEG template before issuing certificates.",
        )
    event.certificate_template_version_id = template.id

    issued: list[EventCertificateRead] = []
    settings = get_settings()
    for registration in registrations:
        if registration.id in existing:
            continue
        hour_record = await db.scalar(
            select(ServiceHourRecord).where(
                ServiceHourRecord.registration_id == registration.id,
                ServiceHourRecord.status == "VERIFIED",
            )
        )
        if hour_record is None:
            continue
        now = datetime.now(UTC)
        raw_cid = (
            registration.volunteer.profile.cid
            if registration.volunteer.profile
            else None
        )
        certificate_id = uuid.uuid4()
        snapshot = EventCertificateRead.model_validate(
            {
                "certificate_number": f"VOL-{certificate_id}",
                "volunteer_name": _name(registration),
                "volunteer_cid": _masked_cid(raw_cid),
                "volunteer_hours": Decimal(hour_record.hours),
                "event_id": event.id,
                "event_title": event.title,
                "event_type_name": event.event_type.name,
                "event_start_at": event.start_at,
                "event_end_at": event.end_at,
                "timezone_name": event.timezone_name,
                "issued_at": now,
                "template_name": template.template_name,
                "brand_label": template.brand_label,
                "certificate_title": template.certificate_title,
                "intro_text": template.intro_text,
                "participation_text": template.participation_text,
                "accent_color": template.accent_color,
                "orientation": template.orientation,
                "organization_name": template.organization_name,
                "organization_logo_data": template.organization_logo_data,
                "background_svg": template.background_svg,
                "html_template": template.html_template,
                "document_template_data": template.document_template_data,
                "document_template_format": template.document_template_format,
                "text_color": template.text_color,
                "font_family": template.font_family,
                "signature_blocks": template.signature_blocks,
                "layout_json": template.layout_json,
                "show_event_type": template.show_event_type,
                "show_event_date": template.show_event_date,
                "show_certificate_number": template.show_certificate_number,
            }
        )
        snapshot_data = snapshot.model_dump(mode="json")
        snapshot_data["html_template"] = template.html_template
        snapshot_data["document_template_data"] = template.document_template_data
        snapshot_data["document_template_format"] = template.document_template_format
        cid_hash = _cid_digest(raw_cid)
        payload = canonical_payload(str(certificate_id), snapshot_data, cid_hash)
        algorithm, signature, public_key, key_id = sign_payload(payload)
        row = EventCertificate(
            id=certificate_id,
            event_id=event.id,
            registration_id=registration.id,
            volunteer_user_id=registration.volunteer_user_id,
            template_version_id=template.id,
            snapshot=snapshot_data,
            cid_hash=cid_hash,
            signature=signature,
            signature_algorithm=algorithm,
            public_key_pem=public_key,
            key_id=key_id,
            issued_by_user_id=actor_id,
            issued_at=now,
        )
        db.add(row)
        issued.append(
            snapshot.model_copy(
                update={
                    "verification_url": f"{settings.frontend_url.rstrip('/')}/verify/{certificate_id}"
                }
            )
        )

    await db.commit()
    return issued


async def get_volunteer_event_certificate(
    db: AsyncSession, event_id: uuid.UUID, user_id: uuid.UUID
) -> EventCertificateRead:
    row = await db.scalar(
        select(EventCertificate).where(
            EventCertificate.event_id == event_id,
            EventCertificate.volunteer_user_id == user_id,
            EventCertificate.status == "ISSUED",
        )
    )
    if row is None:
        raise HTTPException(404, "No certificate has been issued for this event")
    data = dict(row.snapshot)
    data["issued_at"] = row.issued_at
    data["verification_url"] = (
        f"{get_settings().frontend_url.rstrip('/')}/verify/{row.id}"
    )
    return EventCertificateRead.model_validate(data)


async def public_certificate_verification(
    db: AsyncSession, certificate_id: uuid.UUID
) -> dict:
    row = await db.get(EventCertificate, certificate_id)
    if row is None:
        raise HTTPException(404, "Certificate not found")
    payload = canonical_payload(str(row.id), row.snapshot, row.cid_hash)
    try:
        public_key_id = hashlib.sha256(row.public_key_pem.encode("ascii")).hexdigest()
    except UnicodeError:
        public_key_id = ""
    cryptographically_valid = (
        row.key_id == public_key_id
        and row.key_id in trusted_key_ids()
        and verify_payload(
            payload, row.signature, row.signature_algorithm, row.public_key_pem
        )
    )
    return {
        "certificate_id": row.id,
        "certificate_number": row.snapshot.get("certificate_number"),
        "volunteer_name": row.snapshot.get("volunteer_name"),
        "event_title": row.snapshot.get("event_title"),
        "volunteer_hours": row.snapshot.get("volunteer_hours"),
        "issued_at": row.issued_at,
        "status": "REVOKED"
        if row.status == "REVOKED"
        else "VALID"
        if cryptographically_valid
        else "INVALID",
        "signature_valid": cryptographically_valid,
        "signature_algorithm": row.signature_algorithm,
        "key_id": row.key_id,
    }


async def verify_certificate_cid(
    db: AsyncSession, certificate_id: uuid.UUID, cid: str
) -> bool:
    row = await db.get(EventCertificate, certificate_id)
    if row is None:
        raise HTTPException(404, "Certificate not found")
    candidate_hash = _cid_digest(cid)
    if len(_normalized_cid(cid)) != 11 or hmac.compare_digest(
        row.cid_hash, _cid_digest(None)
    ):
        return False
    return hmac.compare_digest(candidate_hash, row.cid_hash)


async def revoke_certificate(
    db: AsyncSession, certificate_id: uuid.UUID, actor_id: uuid.UUID, reason: str
) -> None:
    row = await db.get(EventCertificate, certificate_id, with_for_update=True)
    if row is None:
        raise HTTPException(404, "Certificate not found")
    event = await db.get(Event, row.event_id)
    if event is None:
        raise HTTPException(404, "Event not found")
    await require_event_management_access(db, event, actor_id)
    if row.status == "REVOKED":
        return
    row.status = "REVOKED"
    row.revoked_by_user_id = actor_id
    row.revoked_at = datetime.now(UTC)
    row.revocation_reason = reason
    await db.commit()
