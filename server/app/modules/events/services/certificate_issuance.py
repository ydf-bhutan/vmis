"""Signed certificate facts, ownership, public verification and revocation."""

import hashlib
import hmac
import uuid
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any, cast

from fastapi import HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.modules.events.models import (
    Event,
    EventCertificate,
    EventCertificateTemplateVersion,
)
from app.modules.events.services.certificate_codes import (
    new_certificate_code,
    normalize_certificate_code,
)
from app.modules.events.services.certificate_designs import (
    INTRO,
    ISSUER,
    CertificateDesign,
    CertificateDetails,
    CertificateFacts,
    CertificateKind,
    CertificateSignatory,
    logo_digests,
    render_certificate,
)
from app.modules.events.services.certificate_signing import (
    canonical_payload,
    sign_payload,
    trusted_key_ids,
    verify_payload,
)
from app.modules.events.services.events import require_event_management_access
from app.modules.notifications.schemas import NotificationSend
from app.modules.notifications.services.notifications import NotificationService
from app.modules.onboarding.models.audit_log import AuditLog
from app.modules.permissions.repositories import get_user_permission_codes
from app.modules.users.models import User

VISIBLE_PDF_STATUSES = ("READY", "LEGACY")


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


# CID matching -------------------------------------------------------------


def _normalized_cid(cid: str | None) -> str:
    return "".join(character for character in (cid or "") if character.isdigit())


def _cid_keys() -> dict[str, bytes]:
    """Return the usable CID hash keys by their stored identifier."""
    settings = get_settings()
    keys = {"jwt": settings.jwt_secret_key.encode("utf-8")}
    configured = settings.certificate_cid_hash_key
    if configured is not None and configured.get_secret_value().strip():
        secret = configured.get_secret_value().encode("utf-8")
        keys["k" + hashlib.sha256(secret).hexdigest()[:12]] = secret
    return keys


def current_cid_key_id() -> str:
    return next(key for key in reversed(_cid_keys()))


def _cid_digest(cid: str | None, key: bytes) -> str:
    return hmac.new(
        key, _normalized_cid(cid).encode("utf-8"), hashlib.sha256
    ).hexdigest()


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
    cid_hash = _cid_digest(
        volunteer.profile.cid if volunteer.profile else None, _cid_keys()[key_id]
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


def verification_url(code: str) -> str:
    return f"{get_settings().frontend_url.rstrip('/')}/verify/{code}"


def facts_for(row: EventCertificate) -> CertificateFacts | None:
    """Return schema 2 facts, or None for a legacy (schema 1) snapshot."""
    if row.snapshot.get("schema_version") != 2:
        return None
    return CertificateFacts.model_validate(row.snapshot)


def signature_is_valid(row: EventCertificate) -> bool:
    payload = canonical_payload(str(row.id), row.snapshot, row.cid_hash)
    try:
        public_key_id = hashlib.sha256(row.public_key_pem.encode("ascii")).hexdigest()
    except UnicodeError:
        return False
    return (
        row.key_id == public_key_id
        and row.key_id in trusted_key_ids()
        and verify_payload(
            payload, row.signature, row.signature_algorithm, row.public_key_pem
        )
    )


def certificate_summary(row: EventCertificate) -> dict[str, Any]:
    """Facts shared by volunteers, managers and the public verification page."""
    facts = facts_for(row)
    if facts is not None:
        return {
            "certificate_code": row.certificate_code,
            "kind": facts.kind,
            "recipient_name": facts.recipient_name,
            "title": facts.title,
            "event_title": facts.event_title,
            "badge_name": facts.badge_name,
            "event_start": facts.event_start if facts.details.event_date else None,
            "event_end": facts.event_end if facts.details.event_date else None,
            "timezone_name": facts.timezone_name,
            "verified_hours": facts.verified_hours if facts.details.hours else None,
            "issuer": facts.issuer,
            "signatories": [
                {"name": item.name, "title": item.title} for item in facts.signatories
            ],
        }
    legacy = row.snapshot
    badge = row.badge_award_id is not None
    return {
        "certificate_code": row.certificate_code,
        "kind": "BADGE" if badge else "EVENT",
        "recipient_name": legacy.get("volunteer_name") or "",
        "title": (
            "Certificate of Recognition"
            if badge
            else legacy.get("certificate_title") or "Certificate of Participation"
        ),
        "event_title": legacy.get("event_title") or None,
        "badge_name": legacy.get("badge_name"),
        "event_start": (
            legacy.get("event_start_at")
            if legacy.get("show_event_date", True)
            else None
        ),
        "event_end": (
            legacy.get("event_end_at") if legacy.get("show_event_date", True) else None
        ),
        "timezone_name": legacy.get("timezone_name") or "Asia/Thimphu",
        "verified_hours": legacy.get("volunteer_hours"),
        "issuer": ISSUER,
        "signatories": [
            {"name": block.get("name", ""), "title": block.get("title", "")}
            for block in legacy.get("signature_blocks") or []
            if (block.get("name") or "").strip()
        ],
    }


def volunteer_certificate_read(row: EventCertificate) -> dict[str, Any]:
    return {
        **certificate_summary(row),
        "issued_at": row.issued_at,
        "verification_url": verification_url(row.certificate_code),
    }


def _owned_downloadable_certificates(user_id: uuid.UUID):
    return select(EventCertificate).where(
        EventCertificate.volunteer_user_id == user_id,
        EventCertificate.status == "ISSUED",
        EventCertificate.pdf_status.in_(VISIBLE_PDF_STATUSES),
    )


async def list_owned_certificates(
    db: AsyncSession,
    user_id: uuid.UUID,
    *,
    offset: int,
    limit: int,
) -> tuple[list[dict[str, Any]], int]:
    query = _owned_downloadable_certificates(user_id)
    total = await db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = await db.scalars(
        query.order_by(EventCertificate.issued_at.desc(), EventCertificate.id.desc())
        .offset(offset)
        .limit(limit)
    )
    return [
        {**certificate_summary(row), "id": row.id, "issued_at": row.issued_at}
        for row in rows
    ], total


async def volunteer_certificate(
    db: AsyncSession,
    user_id: uuid.UUID,
    *,
    event_id: uuid.UUID | None = None,
    award_id: uuid.UUID | None = None,
    certificate_id: uuid.UUID | None = None,
) -> EventCertificate:
    """Return the owner's downloadable certificate or a 404."""
    if certificate_id is not None:
        lookup = EventCertificate.id == certificate_id
        message = "Certificate not found"
    elif event_id is not None:
        lookup = EventCertificate.event_id == event_id
        message = "No certificate has been issued for this event"
    elif award_id is not None:
        lookup = EventCertificate.badge_award_id == award_id
        message = "No certificate has been issued for this badge"
    else:
        raise ValueError("A certificate selector is required")
    row = await db.scalar(_owned_downloadable_certificates(user_id).where(lookup))
    if row is None:
        raise HTTPException(404, message)
    return row


# Public verification ------------------------------------------------------


async def find_certificate(db: AsyncSession, reference: str) -> EventCertificate | None:
    """Find a certificate by its printed code or by a legacy UUID link."""
    code = normalize_certificate_code(reference)
    if code is not None:
        return await db.scalar(
            select(EventCertificate).where(EventCertificate.certificate_code == code)
        )
    try:
        certificate_id = uuid.UUID(reference.strip())
    except ValueError:
        return None
    return await db.get(EventCertificate, certificate_id)


async def public_certificate_verification(
    db: AsyncSession, reference: str
) -> dict[str, Any]:
    row = await find_certificate(db, reference)
    if row is None or (row.status == "ISSUED" and row.pdf_status == "PENDING"):
        raise HTTPException(404, "Certificate not found")
    valid = signature_is_valid(row)
    return {
        **certificate_summary(row),
        "issued_at": row.issued_at,
        "status": "REVOKED"
        if row.status == "REVOKED"
        else "VALID"
        if valid
        else "INVALID",
        "signature_valid": valid,
        "revoked_at": row.revoked_at,
        "pdf_sha256": row.pdf_sha256,
        "signature_algorithm": row.signature_algorithm,
        "key_fingerprint": row.key_id[:16],
        "checked_at": datetime.now(UTC),
    }


async def public_certificate_preview(db: AsyncSession, reference: str) -> str:
    """Draw a valid certificate from its signed facts for the public check page.

    Only valid certificates get a picture, so a revoked or altered record never
    looks genuine. Signature images are left out: the page is public, and the
    signatories' names and titles are enough to compare with a paper copy.
    """
    row = await find_certificate(db, reference)
    facts = None if row is None else facts_for(row)
    if (
        row is None
        or facts is None
        or row.status != "ISSUED"
        or row.pdf_status == "PENDING"
        or not signature_is_valid(row)
    ):
        raise HTTPException(404, "No certificate picture is available")
    return render_certificate(facts, verification_url(row.certificate_code), {})


async def verify_certificate_cid(
    db: AsyncSession, certificate_id: uuid.UUID, cid: str
) -> bool:
    row = await db.get(EventCertificate, certificate_id)
    if row is None:
        raise HTTPException(404, "Certificate not found")
    key = _cid_keys().get(row.cid_hash_key_id)
    if (
        key is None
        or len(_normalized_cid(cid)) != 11
        or hmac.compare_digest(row.cid_hash, _cid_digest(None, key))
    ):
        return False
    return hmac.compare_digest(_cid_digest(cid, key), row.cid_hash)


# Listing and revocation ---------------------------------------------------


def _recipient_expression():
    return func.coalesce(
        EventCertificate.snapshot["recipient_name"].astext,
        EventCertificate.snapshot["volunteer_name"].astext,
    )


async def list_certificates(
    db: AsyncSession,
    *,
    offset: int,
    limit: int,
    event_id: uuid.UUID | None = None,
    search: str | None = None,
    kind: CertificateKind | None = None,
    status: str | None = None,
) -> tuple[list[dict[str, Any]], int]:
    query = select(EventCertificate)
    if event_id is not None:
        query = query.where(EventCertificate.event_id == event_id)
    if kind == "EVENT":
        query = query.where(EventCertificate.event_id.is_not(None))
    elif kind == "BADGE":
        query = query.where(EventCertificate.badge_award_id.is_not(None))
    if status in {"ISSUED", "REVOKED"}:
        query = query.where(EventCertificate.status == status)
    if search and search.strip():
        code = normalize_certificate_code(search)
        escaped = (
            search.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        )
        pattern = f"%{escaped}%"
        subject = func.coalesce(
            EventCertificate.snapshot["event_title"].astext,
            EventCertificate.snapshot["badge_name"].astext,
        )
        conditions = [
            _recipient_expression().ilike(pattern, escape="\\"),
            subject.ilike(pattern, escape="\\"),
            EventCertificate.certificate_code.ilike(pattern, escape="\\"),
        ]
        if code is not None:
            conditions.append(EventCertificate.certificate_code == code)
        query = query.where(or_(*conditions))
    total = (
        await db.scalar(
            select(func.count()).select_from(query.order_by(None).subquery())
        )
        or 0
    )
    rows = await db.scalars(
        query.order_by(EventCertificate.issued_at.desc(), EventCertificate.id.desc())
        .offset(offset)
        .limit(limit)
    )
    return [
        {
            "id": row.id,
            **certificate_summary(row),
            "issued_at": row.issued_at,
            "status": row.status,
            "revoked_at": row.revoked_at,
            "pdf_ready": row.pdf_status in VISIBLE_PDF_STATUSES,
        }
        for row in rows
    ], total


async def require_certificate_list_access(
    db: AsyncSession, actor_id: uuid.UUID, event_id: uuid.UUID | None
) -> None:
    permissions = await get_user_permission_codes(db, actor_id)
    if "certificates.revoke" in permissions:
        return
    if event_id is None or "events.update" not in permissions:
        raise HTTPException(403, "You do not have permission to view certificates")
    event = await db.get(Event, event_id)
    if event is None:
        raise HTTPException(404, "Event not found")
    await require_event_management_access(db, event, actor_id)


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
    db.add(
        AuditLog(
            actor_user_id=actor_id,
            action="revoke",
            entity_type="event_certificate",
            entity_id=row.id,
            changes={
                "certificate_code": row.certificate_code,
                "event_id": str(row.event_id) if row.event_id else None,
                "badge_award_id": str(row.badge_award_id)
                if row.badge_award_id
                else None,
                "reason": reason,
            },
        )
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
