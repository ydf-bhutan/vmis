from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.locations.repositories.location_repository import (
    get_by_id as get_location,
)
from app.modules.onboarding.services.common import (
    WorkflowActor,
    changes,
    emit,
    found,
    lock_users,
    mutation,
)
from app.modules.users.models import UserProfile
from app.modules.volunteers.models import VolunteerProfile
from app.modules.volunteers.schemas import PersonalProfileUpdate, VolunteerProfileUpdate


async def update_personal(
    db: AsyncSession, actor: WorkflowActor, data: PersonalProfileUpdate
) -> UserProfile:
    actor.require("profile.update")
    async with mutation(db):
        await lock_users(db, actor.user_id)
        row = await db.get(UserProfile, actor.user_id)
        if row is None:
            if not data.first_name or not data.last_name:
                raise HTTPException(
                    422,
                    "First and last name are required to create the personal profile",
                )
            row = UserProfile(
                user_id=actor.user_id,
                first_name=data.first_name,
                last_name=data.last_name,
            )
            db.add(row)
        if data.location_id:
            found(
                await get_location(db, data.location_id, active_only=True),
                "Active location",
            )
        changes(row, data.model_dump(exclude_unset=True))
        await emit(
            db,
            actor,
            "user_profile",
            actor.user_id,
            "UPDATED",
            recipient=actor.user_id,
            data={"fields": sorted(data.model_fields_set)},
        )
    return row


async def update_volunteer(
    db: AsyncSession, actor: WorkflowActor, data: VolunteerProfileUpdate
) -> VolunteerProfile:
    actor.require_role("VOLUNTEER")
    async with mutation(db):
        await lock_users(db, actor.user_id)
        row = await db.scalar(
            select(VolunteerProfile).where(VolunteerProfile.user_id == actor.user_id)
        )
        if row is None:
            row = VolunteerProfile(user_id=actor.user_id, skills=[], interests=[])
            db.add(row)
            await db.flush()
        changes(row, data.model_dump(exclude_unset=True))
        await emit(
            db,
            actor,
            "volunteer_profile",
            row.id,
            "UPDATED",
            recipient=actor.user_id,
            data={"fields": sorted(data.model_fields_set)},
        )
    return row
