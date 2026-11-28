from collections.abc import Awaitable, Callable
from urllib.parse import urlsplit

import httpx
from fastapi import Depends, Header, HTTPException

from app.core.config import Settings, get_settings

SITEVERIFY_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify"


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
        try:
            async with httpx.AsyncClient(timeout=5.0, trust_env=False) as client:
                response = await client.post(
                    SITEVERIFY_URL,
                    data={"secret": secret.get_secret_value(), "response": token},
                )
                response.raise_for_status()
                result = response.json()
        except (httpx.HTTPError, ValueError):
            raise HTTPException(503, unavailable) from None

        if not isinstance(result, dict) or not isinstance(result.get("success"), bool):
            raise HTTPException(503, unavailable)
        if not result["success"] and "internal-error" in (
            result.get("error-codes") or []
        ):
            raise HTTPException(503, unavailable)
        if (
            result["success"] is not True
            or result.get("action") != action
            or result.get("hostname") != urlsplit(settings.frontend_url).hostname
        ):
            raise HTTPException(
                403, "The security check could not be verified. Try again."
            )

    return verify
