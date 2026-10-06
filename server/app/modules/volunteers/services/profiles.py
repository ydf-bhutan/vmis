from fastapi import HTTPException
from sqlalchemy import func, select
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
from app.modules.resources.models import VolunteerTerm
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
        location = None
        if data.location_id:
            location = found(
                await get_location(db, data.location_id, active_only=True),
                "Active location",
            )
        changes(row, data.model_dump(exclude_unset=True))
        if {"first_name", "middle_name", "last_name"} & data.model_fields_set:
            full_name = " ".join(
                name
                for name in (row.first_name, row.middle_name, row.last_name)
                if name
            )
            # Split names permit 302 characters; retain them without truncation.
            row.full_name = full_name if len(full_name) <= 200 else None
        if location is not None:
            row.country_id = location.country_id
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
        if "volunteer_term" in data.model_fields_set:
            term = await db.scalar(
                select(VolunteerTerm).where(
                    func.lower(VolunteerTerm.name)
                    == (data.volunteer_term or "").lower(),
                    VolunteerTerm.is_active.is_(True),
                )
            )
            row.volunteer_term_id = term.id if term else None
            row.term = term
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
