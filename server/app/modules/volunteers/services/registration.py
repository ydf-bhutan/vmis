import uuid

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.onboarding.services.common import (
    WorkflowActor,
    emit,
    lock_users,
    mutation,
    now,
)
from app.modules.users.models import User, UserStatus


async def ensure_volunteer_access(
    db: AsyncSession, actor: WorkflowActor, user_id: uuid.UUID
) -> None:
    """Enroll under the caller's user lock and transaction."""
    user = await db.get(User, user_id)
    if not user or user.status != UserStatus.ACTIVE or not user.email_verified_at:
        raise HTTPException(403, "Verify your email before joining as a volunteer")
    if user.volunteer_enrolled_at is not None:
        return
    user.volunteer_enrolled_at = now()
    await emit(
        db, actor, "user_role", user_id, "VOLUNTEER_REGISTERED", recipient=user_id
    )


async def register_existing_account(db: AsyncSession, actor: WorkflowActor) -> None:
    """Enroll the current account without changing its role."""
    async with mutation(db):
        await lock_users(db, actor.user_id)
        await ensure_volunteer_access(db, actor, actor.user_id)
