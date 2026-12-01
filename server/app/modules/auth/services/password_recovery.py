import asyncio
import hmac
import logging
from datetime import timedelta
from time import monotonic

from fastapi import HTTPException
from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.modules.auth.services.account_links import queue_account_link
from app.modules.users.models import UserStatus
from app.modules.users.repositories.users import get_user_by_email_for_update

logger = logging.getLogger(__name__)

# Atomically add the expiry on first use so counters cannot become permanent.
INCREMENT_WINDOW = """
local count = redis.call('INCR', KEYS[1])
if count == 1 then redis.call('EXPIRE', KEYS[1], ARGV[1]) end
return count
"""

UNAVAILABLE = "Password recovery is temporarily unavailable. Contact your VMIS administrator for help."


async def request_password_recovery(
    session: AsyncSession, settings: Settings, email: str, source_ip: str | None
) -> None:
    if not settings.email_enabled or settings.turnstile_secret_key is None:
        raise HTTPException(503, UNAVAILABLE)

    started = monotonic()
    email = email.lower()

    def limit_key(kind: str, value: str) -> str:
        digest = hmac.digest(
            settings.jwt_secret_key.encode(),
            f"password-recovery:{kind}:{value}".encode(),
            "sha256",
        ).hex()
        return (
            f"{settings.notification_namespace}:auth:password-recovery:{kind}:{digest}"
        )

    try:
        async with Redis.from_url(
            settings.redis_url.get_secret_value(),
            socket_connect_timeout=2,
            socket_timeout=2,
        ) as redis:
            count = await redis.eval(  # type: ignore[misc]
                INCREMENT_WINDOW, 1, limit_key("ip", source_ip or "unknown"), 600
            )
            if count > 20:
                raise HTTPException(
                    429, "Too many requests. Try again in a few minutes."
                )
            allowed = await redis.set(limit_key("email", email), "1", ex=600, nx=True)
    except RedisError:
        logger.warning("Password recovery rate limiter unavailable")
        raise HTTPException(503, UNAVAILABLE) from None

    if allowed:
        try:
            user = await get_user_by_email_for_update(session, email)
            if user and user.status == UserStatus.ACTIVE and user.email_verified_at:
                # Leave existing links usable until expiry or a successful password reset.
                await queue_account_link(
                    session, user, "RECOVERY", settings, timedelta(minutes=30)
                )
            await session.commit()
        except SQLAlchemyError:
            await session.rollback()
            # Keep the public response independent of whether an account matched.
            logger.error("Unable to queue password recovery email")

    # Reduce timing differences between queued, unmatched and throttled requests.
    await asyncio.sleep(max(0, 0.35 - (monotonic() - started)))
