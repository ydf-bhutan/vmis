from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.locations.models import Country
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
from app.modules.qualifications.repositories import qualifications
from app.modules.users.models import User, UserProfile
from app.modules.users.repositories.users import find_duplicate
from app.modules.volunteer_terms.models.volunteer_term import VolunteerTerm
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
            if not data.first_name:
                raise HTTPException(
                    422,
                    "First name is required to create the personal profile",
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
        values = data.model_dump(exclude_unset=True)
        if "username" in values:
            assert data.username is not None
            user = found(await db.get(User, actor.user_id), "User")
            if await find_duplicate(
                db, user.email, data.username, exclude_user_id=user.id
            ):
                raise HTTPException(409, "This username is already in use")
            user.username = data.username
        country_id = data.country_id if "country_id" in values else row.country_id
        if location is not None:
            if "country_id" in values and country_id != location.country_id:
                raise HTTPException(
                    422, "Location does not belong to the selected country"
                )
            country_id = location.country_id
        elif (
            "country_id" in values
            and country_id != row.country_id
            and "location_id" not in values
        ):
            # Changing countries cannot retain another country's geography.
            values["location_id"] = None
        if country_id:
            country = await db.get(Country, country_id)
            if country is None or not country.is_active:
                raise HTTPException(422, "Selected country is unavailable")
        if "qualification_id" in values or "qualification" in values:
            if "qualification_id" in values:
                record = (
                    await qualifications.get(db, data.qualification_id)
                    if data.qualification_id
                    else None
                )
                if data.qualification_id and (record is None or not record.is_active):
                    raise HTTPException(422, "Selected qualification is unavailable")
                if "qualification" in values and data.qualification != (
                    record.name if record else None
                ):
                    raise HTTPException(422, "Qualification ID and name do not match")
            else:
                record = (
                    await qualifications.by_name(db, data.qualification)
                    if data.qualification
                    else None
                )
                if data.qualification and (record is None or not record.is_active):
                    raise HTTPException(422, "Selected qualification is unavailable")
            row.qualification_id = record.id if record else None
            row.qualification_record = record
            row.qualification = record.name if record else None
        changes(
            row,
            {
                key: value
                for key, value in values.items()
                if key
                not in {"qualification", "qualification_id", "country_id", "username"}
            },
        )
        row.country_id = country_id
        if {"country_id", "location_id"} & values.keys():
            row.dzongkhag = row.gewog = row.village = None
        if {"first_name", "middle_name", "last_name"} & data.model_fields_set:
            full_name = " ".join(
                name
                for name in (row.first_name, row.middle_name, row.last_name)
                if name
            )
            # Split names permit 302 characters; retain them without truncation.
            row.full_name = full_name if len(full_name) <= 200 else None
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
    actor.require("volunteers.profile.update_own")
    async with mutation(db):
        await lock_users(db, actor.user_id)
        row = await db.scalar(
            select(VolunteerProfile).where(VolunteerProfile.user_id == actor.user_id)
        )
        if row is None:
            row = VolunteerProfile(user_id=actor.user_id, skills=[], interests=[])
            db.add(row)
            await db.flush()
        if {"volunteer_term", "volunteer_term_id"} & data.model_fields_set:
            if "volunteer_term_id" in data.model_fields_set:
                term = (
                    await db.get(VolunteerTerm, data.volunteer_term_id)
                    if data.volunteer_term_id
                    else None
                )
                if data.volunteer_term_id and (term is None or not term.is_active):
                    raise HTTPException(422, "Selected volunteer term is unavailable")
                if (
                    "volunteer_term" in data.model_fields_set
                    and data.volunteer_term != (term.name if term else None)
                ):
                    raise HTTPException(422, "Volunteer term ID and name do not match")
            else:
                term = await db.scalar(
                    select(VolunteerTerm).where(
                        func.lower(VolunteerTerm.name)
                        == (data.volunteer_term or "").lower(),
                        VolunteerTerm.is_active.is_(True),
                    )
                )
                if data.volunteer_term and term is None:
                    raise HTTPException(422, "Selected volunteer term is unavailable")
            row.volunteer_term_id = term.id if term else None
            row.term = term
            row.volunteer_term = None
        changes(
            row,
            {
                key: value
                for key, value in data.model_dump(exclude_unset=True).items()
                if key not in {"volunteer_term", "volunteer_term_id"}
            },
        )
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
