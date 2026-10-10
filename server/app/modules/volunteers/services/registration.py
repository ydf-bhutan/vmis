from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.onboarding.services.common import (
    WorkflowActor,
    emit,
    lock_users,
    mutation,
    now,
)
from app.modules.roles.models import Role, UserRole


async def register_existing_account(db: AsyncSession, actor: WorkflowActor) -> None:
    """Self-registration adds only VOLUNTEER to the current ACTIVE account."""
    async with mutation(db):
        await lock_users(db, actor.user_id)
        role = await db.scalar(
            select(Role).where(Role.code == "VOLUNTEER", Role.is_active.is_(True))
        )
        if role is None:
            raise HTTPException(503, "Volunteer registration is currently unavailable")
        relation = await db.get(UserRole, (actor.user_id, role.id))
        if relation is not None:
            if relation.expires_at and relation.expires_at <= now():
                raise HTTPException(
                    403, "Your Volunteer role has expired; contact an administrator"
                )
            return
        db.add(
            UserRole(
                user_id=actor.user_id,
                role_id=role.id,
                assigned_by_user_id=actor.user_id,
            )
        )
        await emit(
            db,
            actor,
            "user_role",
            actor.user_id,
            "VOLUNTEER_REGISTERED",
            recipient=actor.user_id,
            data={"role": "VOLUNTEER"},
        )
