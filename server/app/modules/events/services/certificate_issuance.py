"""Signed certificate facts, ownership, public verification and revocation."""

import uuid
from datetime import UTC, datetime
from decimal import Decimal
from typing import cast

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.services.capture import capture
from app.modules.events.models import (
    Event,
    EventCertificate,
    EventCertificateTemplateVersion,
)
from app.modules.events.schemas.certificate_facts import (
    INTRO,
    ISSUER,
    CertificateDesign,
    CertificateDetails,
    CertificateFacts,
    CertificateKind,
    CertificateSignatory,
)
from app.modules.events.services.certificate_artwork import logo_digests
from app.modules.events.services.certificate_codes import new_certificate_code
from app.modules.events.services.certificate_records import certificate_summary
from app.modules.events.services.certificate_signatures import (
    cid_digest,
    cid_keys,
    current_cid_key_id,
)
from app.modules.events.services.certificate_signing import (
    canonical_payload,
    sign_payload,
)
from app.modules.events.services.event_access import require_event_management_access
from app.modules.notifications.schemas.notification import NotificationSend
from app.modules.notifications.services.notifications import NotificationService
from app.modules.permissions.repositories import get_user_permission_codes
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


# Issuance -----------------------------------------------------------------


async def active_certificate_template(
    db: AsyncSession,
    kind: CertificateKind,
    template_id: uuid.UUID | None = None,
) -> EventCertificateTemplateVersion:
    """Return the pinned or active schema 2 template, share-locked for issuance."""
    query = select(EventCertificateTemplateVersion).where(
        EventCertificateTemplateVersion.id == template_id
        if template_id
        else (
            EventCertificateTemplateVersion.is_active.is_(True)
            & (EventCertificateTemplateVersion.kind == kind)
        )
    )
    template = await db.scalar(query.with_for_update(read=True, key_share=True))
    if template is None or template.schema_version != 2:
        raise HTTPException(503, "An active certificate template is required")
    return template


async def unused_certificate_code(db: AsyncSession, year: int) -> str:
    for _ in range(8):
        code = new_certificate_code(year)
        if not await db.scalar(
            select(EventCertificate.id).where(EventCertificate.certificate_code == code)
        ):
            return code
    raise HTTPException(503, "Could not allocate a certificate code")


def template_signatories(
    template: EventCertificateTemplateVersion,
) -> list[CertificateSignatory]:
    return [
        CertificateSignatory.model_validate(
            {
                key: block.get(key)
                for key in ("name", "title", "file_id", "sha256")
                if block.get(key) not in (None, "")
            }
        )
        for block in template.signature_blocks or []
        if (block.get("name") or "").strip()
    ]


def certificate_facts(
    template: EventCertificateTemplateVersion,
    *,
    code: str,
    recipient: str,
    verified_hours: Decimal,
    issued_at: datetime,
    event: Event | None = None,
    badge_name: str | None = None,
) -> CertificateFacts:
    signatories = template_signatories(template)
    digests = logo_digests()
    for signatory in signatories:
        if signatory.file_id and signatory.sha256:
            digests[f"signature:{signatory.file_id}"] = signatory.sha256
    return CertificateFacts(
        certificate_code=code,
        kind="BADGE" if badge_name else "EVENT",
        recipient_name=recipient,
        title=template.certificate_title,
        intro=INTRO,
        statement=template.participation_text,
        event_title=event.title if event else None,
        badge_name=badge_name,
        event_type_name=event.event_type.name if event else None,
        event_start=event.start_at if event else None,
        event_end=event.end_at if event else None,
        timezone_name=event.timezone_name if event else "Asia/Thimphu",
        verified_hours=Decimal(verified_hours).quantize(Decimal("0.01")),
        issued_at=issued_at,
        issuer=ISSUER,
        signatories=signatories,
        details=CertificateDetails(
            event_date=template.show_event_date,
            hours=template.show_hours,
            event_type=template.show_event_type,
        ),
        design=cast(CertificateDesign, template.design or "CLASSIC"),
        template_version_id=str(template.id),
        asset_digests=digests,
    )


async def sign_certificate(
    db: AsyncSession,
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
    """Build and sign a schema 2 certificate. Its PDF is produced after commit."""
    kind: CertificateKind = "BADGE" if badge_award_id else "EVENT"
    if template.kind != kind:
        raise HTTPException(503, "The certificate template does not match this type")
    certificate_id = uuid.uuid4()
    issued_at = datetime.now(UTC)
    code = await unused_certificate_code(db, issued_at.year)
    facts = certificate_facts(
        template,
        code=code,
        recipient=recipient_name(volunteer),
        verified_hours=verified_hours,
        issued_at=issued_at,
        event=event,
        badge_name=badge_name,
    )
    snapshot = facts.model_dump(mode="json")
    key_id = current_cid_key_id()
    cid_hash = cid_digest(
        volunteer.profile.cid if volunteer.profile else None, cid_keys()[key_id]
    )
    payload = canonical_payload(str(certificate_id), snapshot, cid_hash)
    algorithm, signature, public_key, signing_key_id = sign_payload(payload)
    return EventCertificate(
        id=certificate_id,
        certificate_code=code,
        event_id=event.id if event else None,
        registration_id=registration_id,
        badge_award_id=badge_award_id,
        volunteer_user_id=volunteer.id,
        template_version_id=template.id,
        snapshot=snapshot,
        cid_hash=cid_hash,
        cid_hash_key_id=key_id,
        signature=signature,
        signature_algorithm=algorithm,
        public_key_pem=public_key,
        key_id=signing_key_id,
        issued_by_user_id=approved_by_user_id,
        issued_at=issued_at,
        status="ISSUED",
        pdf_status="PENDING",
        pdf_attempts=0,
        pdf_retry_at=issued_at,
    )


async def revoke_certificate(
    db: AsyncSession, certificate_id: uuid.UUID, actor_id: uuid.UUID, reason: str
) -> None:
    row = await db.get(EventCertificate, certificate_id, with_for_update=True)
    if row is None:
        raise HTTPException(404, "Certificate not found")
    permissions = await get_user_permission_codes(db, actor_id)
    if "certificates.revoke" not in permissions:
        event = await db.get(Event, row.event_id) if row.event_id else None
        if event is None or "events.update" not in permissions:
            raise HTTPException(404, "Certificate not found")
        await require_event_management_access(db, event, actor_id)
    if row.status == "REVOKED":
        return
    row.status = "REVOKED"
    row.revoked_by_user_id = actor_id
    row.revoked_at = datetime.now(UTC)
    row.revocation_reason = reason
    summary = certificate_summary(row)
    subject = summary["badge_name"] or summary["event_title"] or summary["title"]
    await capture(
        db,
        actor_user_id=actor_id,
        action="revoke",
        entity_type="event_certificate",
        entity_id=row.id,
        changes={
            "certificate_code": row.certificate_code,
            "event_id": str(row.event_id) if row.event_id else None,
            "badge_award_id": str(row.badge_award_id) if row.badge_award_id else None,
            "reason": reason,
        },
    )
    await NotificationService(db).send(
        NotificationSend(
            type="CERTIFICATE_REVOKED",
            category="RECOGNITION",
            title="Your certificate was revoked",
            body=f'Your certificate for "{subject}" was revoked. Reason: {reason}',
            recipient_ids=[row.volunteer_user_id],
            action_path=(
                f"/dashboard/volunteer-events/{row.event_id}"
                if row.event_id
                else "/dashboard/volunteer-progress"
            ),
            idempotency_key=f"certificate-revoked:{row.id}",
        )
    )
    await db.commit()
