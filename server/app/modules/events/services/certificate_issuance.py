"""Signed certificate snapshots, ownership and public verification."""

import hashlib
import hmac
import uuid
from datetime import UTC, datetime
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.modules.events.models import (
    Event,
    EventCertificate,
    EventCertificateTemplateVersion,
)
from app.modules.events.schemas.event import EventCertificateRead
from app.modules.events.services.certificate_signing import (
    canonical_payload,
    sign_payload,
    trusted_key_ids,
    verify_payload,
)
from app.modules.events.services.events import (
    _sample_certificate_template,
    require_event_management_access,
)
from app.modules.users.models import User


def recipient_name(user: User) -> str:
    profile = user.profile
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
        or user.email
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


async def active_certificate_template(
    db: AsyncSession, template_id: uuid.UUID | None = None
) -> EventCertificateTemplateVersion:
    query = select(EventCertificateTemplateVersion)
    template = await db.scalar(
        query.where(
            EventCertificateTemplateVersion.id == template_id
            if template_id
            else EventCertificateTemplateVersion.is_active.is_(True)
        ).with_for_update(read=True, key_share=True)
    )
    if template is None:
        raise HTTPException(503, "An active certificate template is required")
    return template


def sign_certificate(
    template: EventCertificateTemplateVersion,
    volunteer: User,
    verified_hours: Decimal,
    *,
    event: Event | None = None,
    registration_id: uuid.UUID | None = None,
    approved_by_user_id: uuid.UUID | None = None,
    badge_award_id: uuid.UUID | None = None,
    badge_name: str | None = None,
) -> EventCertificate:
    certificate_id = uuid.uuid4()
    issued_at = datetime.now(UTC)
    raw_cid = volunteer.profile.cid if volunteer.profile else None
    snapshot = _sample_certificate_template(template).model_copy(
        update={
            "certificate_number": f"VOL-{certificate_id}",
            "volunteer_name": recipient_name(volunteer),
            "volunteer_cid": _masked_cid(raw_cid),
            "volunteer_hours": verified_hours,
            "event_id": event.id if event else None,
            "event_title": event.title if event else "",
            "event_type_name": event.event_type.name if event else "",
            "event_start_at": event.start_at if event else None,
            "event_end_at": event.end_at if event else None,
            "timezone_name": event.timezone_name if event else "Asia/Thimphu",
            "badge_name": badge_name,
            "issued_at": issued_at,
        }
    )
    if badge_name:
        # Event artwork and DOCX text may contain fixed participation wording.
        # Carry over approved branding and signatures with VMIS badge wording.
        snapshot = snapshot.model_copy(
            update={
                "brand_label": "VMIS ? VOLUNTEER RECOGNITION",
                "certificate_title": "Certificate of Recognition",
                "intro_text": "This certifies that",
                "participation_text": "earned the volunteer badge",
                "layout_json": None,
                "html_template": None,
                "background_svg": None,
                "document_template_format": None,
                "document_template_data": None,
            }
        )
    snapshot_data = snapshot.model_dump(mode="json")
    snapshot_data["html_template"] = snapshot.html_template
    snapshot_data["document_template_data"] = snapshot.document_template_data
    cid_hash = _cid_digest(raw_cid)
    payload = canonical_payload(str(certificate_id), snapshot_data, cid_hash)
    algorithm, signature, public_key, key_id = sign_payload(payload)
    return EventCertificate(
        id=certificate_id,
        event_id=event.id if event else None,
        registration_id=registration_id,
        badge_award_id=badge_award_id,
        volunteer_user_id=volunteer.id,
        template_version_id=template.id,
        snapshot=snapshot_data,
        cid_hash=cid_hash,
        signature=signature,
        signature_algorithm=algorithm,
        public_key_pem=public_key,
        key_id=key_id,
        issued_by_user_id=approved_by_user_id,
        issued_at=issued_at,
    )


def issued_certificate_read(row: EventCertificate) -> EventCertificateRead:
    return EventCertificateRead.model_validate(
        {
            **row.snapshot,
            "issued_at": row.issued_at,
            "verification_url": f"{get_settings().frontend_url.rstrip('/')}/verify/{row.id}",
        }
    )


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
    return issued_certificate_read(row)


async def get_volunteer_badge_certificate(
    db: AsyncSession, award_id: uuid.UUID, user_id: uuid.UUID
) -> EventCertificateRead:
    row = await db.scalar(
        select(EventCertificate).where(
            EventCertificate.badge_award_id == award_id,
            EventCertificate.volunteer_user_id == user_id,
            EventCertificate.status == "ISSUED",
        )
    )
    if row is None:
        raise HTTPException(404, "No certificate has been issued for this badge")
    return issued_certificate_read(row)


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
        "event_title": row.snapshot.get("event_title") or None,
        "badge_name": row.snapshot.get("badge_name"),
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
    event = await db.get(Event, row.event_id) if row.event_id else None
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
