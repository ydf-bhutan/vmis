"""Public certificate checks."""

import hmac
import uuid
from datetime import UTC, datetime
from typing import Any

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.events.models import EventCertificate
from app.modules.events.services.certificate_codes import normalize_certificate_code
from app.modules.events.services.certificate_designs import render_certificate
from app.modules.events.services.certificate_records import certificate_summary
from app.modules.events.services.certificate_signatures import (
    cid_digest,
    cid_keys,
    facts_for,
    normalized_cid,
    signature_is_valid,
    verification_url,
)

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
    key = cid_keys().get(row.cid_hash_key_id)
    if (
        key is None
        or len(normalized_cid(cid)) != 11
        or hmac.compare_digest(row.cid_hash, cid_digest(None, key))
    ):
        return False
    return hmac.compare_digest(cid_digest(cid, key), row.cid_hash)
