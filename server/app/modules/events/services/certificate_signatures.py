"""Checking that an issued certificate is unchanged."""

import hashlib
import hmac

from app.core.config import get_settings
from app.modules.events.models import EventCertificate
from app.modules.events.schemas.certificate_facts import CertificateFacts
from app.modules.events.services.certificate_signing import (
    canonical_payload,
    trusted_key_ids,
    verify_payload,
)

# CID matching -------------------------------------------------------------


def normalized_cid(cid: str | None) -> str:
    return "".join(character for character in (cid or "") if character.isdigit())


def cid_keys() -> dict[str, bytes]:
    """Return the usable CID hash keys by their stored identifier."""
    settings = get_settings()
    keys = {"jwt": settings.jwt_secret_key.encode("utf-8")}
    configured = settings.certificate_cid_hash_key
    if configured is not None and configured.get_secret_value().strip():
        secret = configured.get_secret_value().encode("utf-8")
        keys["k" + hashlib.sha256(secret).hexdigest()[:12]] = secret
    return keys


def current_cid_key_id() -> str:
    return next(key for key in reversed(cid_keys()))


def cid_digest(cid: str | None, key: bytes) -> str:
    return hmac.new(
        key, normalized_cid(cid).encode("utf-8"), hashlib.sha256
    ).hexdigest()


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
