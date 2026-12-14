"""Authoritative password attempt state for callers holding the user row lock."""

from datetime import UTC, datetime, timedelta
from math import ceil

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.modules.auth.services.security import DUMMY_PASSWORD_HASH, verify_password
from app.modules.users.models import User

FAILURES_PER_COOLDOWN = 5
OBSERVATION = timedelta(minutes=15)
IDLE_DECAY = timedelta(hours=1)
COOLDOWNS = (30, 120, 900)


def invalid_credentials() -> HTTPException:
    return HTTPException(
        401, "Invalid credentials", headers={"Cache-Control": "no-store"}
    )


def reset_password_attempts(user: User) -> None:
    user.failed_login_attempts = 0
    user.locked_until = None
    user.password_last_failed_at = None
    user.password_cooldown_level = 0


async def check_locked_password(
    db: AsyncSession, user: User, password: str, *, public: bool = False
) -> None:
    now = datetime.now(UTC)
    if user.locked_until and user.locked_until > now:
        if public:
            # Release the row lock before spending Argon2 time on a blocked request.
            await db.rollback()
            await run_in_threadpool(verify_password, password, DUMMY_PASSWORD_HASH)
            raise invalid_credentials()
        raise HTTPException(
            429,
            "Too many password attempts. Try again shortly.",
            headers={
                "Retry-After": str(ceil((user.locked_until - now).total_seconds())),
                "Cache-Control": "no-store",
            },
        )

    if await run_in_threadpool(verify_password, password, user.password_hash):
        reset_password_attempts(user)
        return

    now = datetime.now(UTC)
    last = user.password_last_failed_at
    if last is not None and now - last >= OBSERVATION:
        user.failed_login_attempts = 0
        if now - last >= IDLE_DECAY:
            user.password_cooldown_level = 0
    user.password_last_failed_at = now
    user.failed_login_attempts += 1
    if user.failed_login_attempts >= FAILURES_PER_COOLDOWN:
        level = min(user.password_cooldown_level or 0, len(COOLDOWNS) - 1)
        user.locked_until = now + timedelta(seconds=COOLDOWNS[level])
        user.password_cooldown_level = level + 1
        user.failed_login_attempts = 0
    await db.commit()
    if public:
        raise invalid_credentials()
    raise HTTPException(400, "Current password is incorrect.")
