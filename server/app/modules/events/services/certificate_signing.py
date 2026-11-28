"""Canonical payload signing and verification for issued certificates."""

import base64
import binascii
import hashlib
import json

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)
from fastapi import HTTPException

from app.core.config import get_settings


def canonical_payload(certificate_id: str, snapshot: dict, cid_hash: str) -> bytes:
    payload = {
        "certificate_id": certificate_id,
        "snapshot": snapshot,
        "cid_hash": cid_hash,
    }
    return json.dumps(
        payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")


def sign_payload(payload: bytes) -> tuple[str, str, str, str]:
    settings = get_settings()
    configured = settings.certificate_signing_private_key_pem
    if configured is None or not configured.get_secret_value().strip():
        raise HTTPException(
            503,
            "Certificate issuance is unavailable until the organization signing key is configured",
        )
    try:
        private_key = serialization.load_pem_private_key(
            configured.get_secret_value().replace("\\n", "\n").encode("utf-8"),
            password=(
                settings.certificate_signing_private_key_passphrase.get_secret_value().encode(
                    "utf-8"
                )
                if settings.certificate_signing_private_key_passphrase
                else None
            ),
        )
    except (ValueError, TypeError) as error:
        raise HTTPException(503, "The certificate signing key is invalid") from error

    if isinstance(private_key, Ed25519PrivateKey):
        algorithm = "Ed25519"
        signature = private_key.sign(payload)
    elif isinstance(private_key, rsa.RSAPrivateKey):
        if private_key.key_size < 2048:
            raise HTTPException(503, "Use an RSA signing key with at least 2048 bits")
        algorithm = "RSA-PSS-SHA256"
        signature = private_key.sign(
            payload,
            padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=32),
            hashes.SHA256(),
        )
    else:
        raise HTTPException(503, "Use an Ed25519 or RSA certificate signing key")

    public_pem = (
        private_key.public_key()
        .public_bytes(
            serialization.Encoding.PEM,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        .decode("ascii")
    )
    key_id = hashlib.sha256(public_pem.encode("ascii")).hexdigest()
    return (
        algorithm,
        base64.b64encode(signature).decode("ascii"),
        public_pem,
        key_id,
    )


def configured_key_id() -> str | None:
    settings = get_settings()
    configured = settings.certificate_signing_private_key_pem
    if configured is None or not configured.get_secret_value().strip():
        return None
    try:
        private_key = serialization.load_pem_private_key(
            configured.get_secret_value().replace("\\n", "\n").encode("utf-8"),
            password=(
                settings.certificate_signing_private_key_passphrase.get_secret_value().encode(
                    "utf-8"
                )
                if settings.certificate_signing_private_key_passphrase
                else None
            ),
        )
    except (ValueError, TypeError):
        return None
    public_pem = private_key.public_key().public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    return hashlib.sha256(public_pem).hexdigest()


def trusted_key_ids() -> set[str]:
    settings = get_settings()
    trusted = set()
    active_key = configured_key_id()
    if active_key:
        trusted.add(active_key)
    for pem in settings.certificate_signing_trusted_public_keys_pem:
        try:
            public_key = serialization.load_pem_public_key(
                pem.replace("\\n", "\n").encode("utf-8")
            )
            public_pem = public_key.public_bytes(
                serialization.Encoding.PEM,
                serialization.PublicFormat.SubjectPublicKeyInfo,
            )
        except (ValueError, TypeError, AttributeError):
            continue
        trusted.add(hashlib.sha256(public_pem).hexdigest())
    return trusted


def verify_payload(
    payload: bytes, signature_b64: str, algorithm: str, public_pem: str
) -> bool:
    try:
        public_key = serialization.load_pem_public_key(public_pem.encode("ascii"))
        signature = base64.b64decode(signature_b64, validate=True)
        if algorithm == "Ed25519" and isinstance(public_key, Ed25519PublicKey):
            public_key.verify(signature, payload)
        elif algorithm == "RSA-PSS-SHA256" and isinstance(public_key, rsa.RSAPublicKey):
            public_key.verify(
                signature,
                payload,
                padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=32),
                hashes.SHA256(),
            )
        else:
            return False
        return True
    except (InvalidSignature, ValueError, TypeError, binascii.Error, UnicodeError):
        return False
