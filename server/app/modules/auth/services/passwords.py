from datetime import UTC, datetime, timedelta

from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.modules.auth.models import AccountActionToken, AuthSession
from app.modules.auth.schemas.auth import ChangePasswordRequest
from app.modules.auth.services.security import hash_password, verify_password
from app.modules.onboarding.services.common import WorkflowActor, emit, mutation
from app.modules.users.models import User, UserStatus


async def change_password(
    db: AsyncSession, actor: WorkflowActor, data: ChangePasswordRequest
) -> None:
    # The user lock serializes password changes and login attempts. Refresh
    # rotation may finish first; revoking every session still covers its result.
    user = await db.scalar(
        select(User)
        .where(User.id == actor.user_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if user is None or user.status != UserStatus.ACTIVE or user.deleted_at:
        raise HTTPException(401, "Invalid bearer token")
    now = datetime.now(UTC)
    if user.locked_until and user.locked_until > now:
        raise HTTPException(
            429,
            "Too many password attempts. Try again in 15 minutes.",
            headers={
                "Retry-After": str(
                    max(1, int((user.locked_until - now).total_seconds()))
                )
            },
        )
    if not await run_in_threadpool(
        verify_password, data.current_password, user.password_hash
    ):
        user.failed_login_attempts += 1
        if user.failed_login_attempts >= 5:
            user.locked_until = now + timedelta(minutes=15)
            user.failed_login_attempts = 0
        await db.commit()
        raise HTTPException(400, "Current password is incorrect.")
    if data.current_password == data.new_password:
        raise HTTPException(
            400, "Choose a password different from your current password."
        )
    async with mutation(db):
        user.password_hash = await run_in_threadpool(hash_password, data.new_password)
        user.password_changed_at = datetime.now(UTC)
        user.failed_login_attempts = 0
        user.locked_until = None
        await db.execute(
            update(AuthSession)
            .where(AuthSession.user_id == user.id, AuthSession.revoked_at.is_(None))
            .values(revoked_at=user.password_changed_at)
        )
        await db.execute(
            update(AccountActionToken)
            .where(
                AccountActionToken.user_id == user.id,
                AccountActionToken.used_at.is_(None),
            )
            .values(used_at=user.password_changed_at)
        )
        await emit(
            db,
            actor,
            "user",
            user.id,
            "PASSWORD_CHANGED",
            data={"fields": ["password"], "sessions_revoked": True},
        )
