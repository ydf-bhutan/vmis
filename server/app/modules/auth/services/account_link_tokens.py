"""Derive delivery tokens without persisting secrets in the email outbox."""

import hashlib
import hmac
import uuid

from app.core.config import Settings


def token_for(token_id: uuid.UUID, settings: Settings) -> str:
    return hmac.new(
        settings.jwt_secret_key.encode(),
        f"vmis-account-action:{token_id}".encode(),
        hashlib.sha256,
    ).hexdigest()
