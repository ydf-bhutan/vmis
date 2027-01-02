from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.modules.audit.services.capture import capture
from app.modules.auth.models import AccountActionToken, AuthSession
from app.modules.auth.schemas.auth import ChangePasswordRequest
from app.modules.auth.services.account_notices import queue_account_notice
from app.modules.auth.services.password_attempts import check_locked_password
from app.modules.auth.services.security import hash_password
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
    await check_locked_password(db, user, data.current_password)
    if data.current_password == data.new_password:
        await db.commit()
        raise HTTPException(
            400, "Choose a password different from your current password."
        )
    async with mutation(db):
        user.password_hash = await run_in_threadpool(hash_password, data.new_password)
        user.password_changed_at = datetime.now(UTC)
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
            recorder=capture,
        )
        await queue_account_notice(db, user, "PASSWORD_CHANGED")
