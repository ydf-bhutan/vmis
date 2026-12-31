"""Issued certificates people may see."""

import uuid
from typing import Any

from fastapi import HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.events.models import Event, EventCertificate
from app.modules.events.schemas.certificate_facts import ISSUER, CertificateKind
from app.modules.events.services.certificate_codes import normalize_certificate_code
from app.modules.events.services.certificate_signatures import (
    facts_for,
    verification_url,
)
from app.modules.events.services.event_access import require_event_management_access
from app.modules.permissions.repositories import get_user_permission_codes

VISIBLE_PDF_STATUSES = ("READY", "LEGACY")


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
