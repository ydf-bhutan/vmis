"""Authenticated encryption for provider secrets; never return plaintext to clients."""

import os

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from app.core.config import Settings
from app.modules.assistant.providers import ProviderError


def _cipher(settings: Settings) -> AESGCM:
    material = (
        settings.vimo_credential_encryption_key.get_secret_value()
        if settings.vimo_credential_encryption_key
        else settings.jwt_secret_key
    )
    key = HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=None,
        info=b"vmis/vimo/credentials/v1",
    ).derive(material.encode("utf-8"))
    return AESGCM(key)


def encrypt_key(settings: Settings, provider: str, key: str) -> bytes:
    nonce = os.urandom(12)
    return nonce + _cipher(settings).encrypt(nonce, key.encode(), provider.encode())


def decrypt_key(settings: Settings, provider: str, ciphertext: bytes) -> str:
    try:
        return (
            _cipher(settings)
            .decrypt(ciphertext[:12], ciphertext[12:], provider.encode())
            .decode("utf-8")
        )
    except (InvalidTag, ValueError, UnicodeError):
        raise ProviderError(
            "The saved API key cannot be decrypted. Contact an administrator."
        ) from None
