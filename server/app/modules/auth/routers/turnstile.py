import logging
from collections.abc import Awaitable, Callable
from typing import Any
from urllib.parse import urlsplit
from uuid import uuid4

import httpx
from fastapi import Depends, Header, HTTPException

from app.core.config import Settings, get_settings

logger = logging.getLogger("uvicorn.error")

SITEVERIFY_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify"
ATTEMPTS = 2
# These mean the deployment is misconfigured, not that the visitor failed.
SETUP_ERRORS = {"missing-input-secret", "invalid-input-secret", "bad-request"}


async def siteverify(secret: str, token: str) -> dict[str, Any] | None:
    """Return Cloudflare's verdict, or None when it could not give one."""
    data = {
        "secret": secret,
        "response": token,
        # Lets a retry repeat the same single-use check safely.
        "idempotency_key": str(uuid4()),
    }
    reason = "unknown"
    async with httpx.AsyncClient(timeout=5.0, trust_env=False) as client:
        for _ in range(ATTEMPTS):
            try:
                response = await client.post(SITEVERIFY_URL, data=data)
                result = response.json()
            except (httpx.HTTPError, ValueError) as error:
                reason = type(error).__name__
                continue
            if not isinstance(result, dict) or not isinstance(
                result.get("success"), bool
            ):
                reason = f"unexpected response, status {response.status_code}"
                continue
            if not result["success"] and "internal-error" in error_codes(result):
                reason = "internal-error"
                continue
            return result
    logger.warning("turnstile_unavailable reason=%s", reason)
    return None


def error_codes(result: dict[str, Any]) -> list[str]:
    codes = result.get("error-codes")
    return [str(code) for code in codes] if isinstance(codes, list) else []


def frontend_hostnames(settings: Settings) -> set[str]:
    """Hostnames that serve the client: the same origins CORS already trusts."""
    origins = [settings.frontend_url, *settings.cors_origins]
    return {name for origin in origins if (name := urlsplit(origin).hostname)}


def require_turnstile(action: str) -> Callable[..., Awaitable[None]]:
    async def verify(
        settings: Settings = Depends(get_settings),
        token: str | None = Header(default=None, alias="X-Turnstile-Token"),
    ) -> None:
        secret = settings.turnstile_secret_key
        if secret is None:
            return
        if not token or len(token) > 2048:
            raise HTTPException(403, "Complete the security check and try again.")

        unavailable = (
            "The security check is temporarily unavailable. Try again shortly."
        )
        result = await siteverify(secret.get_secret_value(), token)
        if result is None:
            raise HTTPException(503, unavailable)

        # Log the reason, never the token, so failures can be diagnosed.
        if not result["success"]:
            codes = error_codes(result)
            if SETUP_ERRORS.intersection(codes):
                logger.error(
                    "turnstile_misconfigured action=%s codes=%s", action, codes
                )
                raise HTTPException(503, unavailable)
            logger.warning("turnstile_rejected action=%s codes=%s", action, codes)
            if "timeout-or-duplicate" in codes:
                raise HTTPException(403, "The security check expired. Try again.")
        elif result.get("action") == action and result.get(
            "hostname"
        ) in frontend_hostnames(settings):
            return
        else:
            logger.warning(
                "turnstile_mismatch action=%s got_action=%r got_hostname=%r",
                action,
                result.get("action"),
                result.get("hostname"),
            )
        raise HTTPException(403, "The security check could not be verified. Try again.")

    return verify
