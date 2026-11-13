from types import SimpleNamespace

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi import HTTPException
from pydantic import SecretStr

from app.modules.events.services import certificate_signing as signing


def test_signed_certificate_detects_tampering_and_unknown_keys(monkeypatch):
    key = Ed25519PrivateKey.generate()
    pem = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode()
    settings = SimpleNamespace(
        certificate_signing_private_key_pem=SecretStr(pem),
        certificate_signing_private_key_passphrase=None,
        certificate_signing_trusted_public_keys_pem=[],
    )
    monkeypatch.setattr(signing, "get_settings", lambda: settings)
    payload = signing.canonical_payload("certificate", {"hours": 2}, "protected")
    algorithm, signature, public, key_id = signing.sign_payload(payload)
    assert key_id in signing.trusted_key_ids()
    assert signing.verify_payload(payload, signature, algorithm, public)
    assert not signing.verify_payload(
        payload + b"tampered", signature, algorithm, public
    )
    assert not signing.verify_payload(payload, "invalid", algorithm, public)
    settings.certificate_signing_private_key_pem = None
    assert key_id not in signing.trusted_key_ids()
    with pytest.raises(HTTPException):
        signing.sign_payload(payload)
