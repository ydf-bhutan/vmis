import uuid

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.services.capture import capture
from app.modules.audit.services.snapshots import account_snapshot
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
    now,
)
from app.modules.qualifications.repositories import qualifications
from app.modules.users.models import User, UserProfile
from app.modules.users.repositories.users import find_user_by_cid
from app.modules.users.services.usernames import (
    ensure_available,
    is_username_conflict,
    username_conflict,
)
from app.modules.volunteers.repositories.profiles import profile_with_programme
from app.modules.volunteers.schemas.profile import (
    PersonalProfileUpdate,
    VolunteerProfileUpdate,
)


async def update_personal(
    db: AsyncSession, actor: WorkflowActor, data: PersonalProfileUpdate
) -> UserProfile:
    async with mutation(db):
        return await apply_personal_update(db, actor, data)


async def apply_personal_update(
    db: AsyncSession,
    actor: WorkflowActor,
    data: PersonalProfileUpdate,
    *,
    target_id: uuid.UUID | None = None,
) -> UserProfile:
    """Apply an update within the caller-owned transaction; never commit here.

    Callers passing another person's target_id must authorize that access first.
    """
    if target_id is None:
        actor.require("profile.update")
    user_id = target_id or actor.user_id
    await lock_users(db, user_id)
    row = await db.get(UserProfile, user_id)
    creating = row is None
    if row is None:
        if not data.first_name:
            raise HTTPException(
                422,
                "First name is required to create the personal profile",
            )
        row = UserProfile(
            user_id=user_id,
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
    if {"nationality_country_id", "cid_status", "cid"} & values.keys():
        nationality_id = values.get(
            "nationality_country_id", getattr(row, "nationality_country_id", None)
        )
        nationality = await db.get(Country, nationality_id) if nationality_id else None
        if nationality is None or not nationality.is_active:
            raise HTTPException(422, "Select your nationality.")
        status = values.get("cid_status", getattr(row, "cid_status", None))
        cid = values.get("cid", getattr(row, "cid", None))
        if not nationality.is_bhutan:
            values.update(cid=None, cid_status=None)
        elif status == "NO_CID":
            values["cid"] = None
        elif status != "HAS_CID" or not cid:
            raise HTTPException(422, "Enter your CID or select I don't have a CID.")
        else:
            values["cid_status"] = "HAS_CID"
    if values.get("cid") and await find_user_by_cid(
        db, values["cid"], exclude_user_id=user_id
    ):
        raise HTTPException(409, "This CID is already in use.")
    username_changed = False
    if "username" in values:
        assert data.username is not None
        user = found(await db.get(User, user_id), "User")
        await ensure_available(db, user.id, data.username)
        username_changed = user.username != data.username
        user.username = data.username
        try:
            await db.flush()
        except IntegrityError as error:
            if is_username_conflict(error):
                raise username_conflict() from error
            raise
    country_id = data.country_id if "country_id" in values else row.country_id
    if location is not None:
        if "country_id" in values and country_id != location.country_id:
            raise HTTPException(422, "Location does not belong to the selected country")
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
    changed_fields = {
        key
        for key, value in values.items()
        if key not in {"username", "qualification", "qualification_id", "country_id"}
        and (creating or getattr(row, key) != value)
    }
    if username_changed:
        changed_fields.add("username")
    if country_id != row.country_id:
        changed_fields.add("country_id")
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
    if "cid" in values:
        try:
            await db.flush()
        except IntegrityError as error:
            original = error.orig
            if any(
                getattr(candidate, "constraint_name", None) == "uq_user_profiles_cid"
                for candidate in (original, getattr(original, "__cause__", None))
            ):
                raise HTTPException(409, "This CID is already in use.") from error
            raise
    if {"first_name", "last_name"} & data.model_fields_set:
        full_name = " ".join(name for name in (row.first_name, row.last_name) if name)
        # Split names permit 201 characters; retain them without truncation.
        row.full_name = full_name if len(full_name) <= 200 else None
    if not changed_fields and not creating:
        return row
    await emit(
        db,
        actor,
        "user_profile",
        user_id,
        "UPDATED",
        recipient=user_id,
        data={"fields": sorted(changed_fields)},
        recorder=capture,
    )
    return row


async def update_volunteer(
    db: AsyncSession, actor: WorkflowActor, data: VolunteerProfileUpdate
) -> UserProfile:
    async with mutation(db):
        return await apply_programme_update(db, actor, data)


async def apply_programme_update(
    db: AsyncSession,
    actor: WorkflowActor,
    data: VolunteerProfileUpdate,
    *,
    target_id: uuid.UUID | None = None,
) -> UserProfile:
    """Apply an update within the caller-owned transaction; never commit here.

    Callers passing another person's target_id must authorize that access first.
    """
    if target_id is None:
        actor.require("profile.update")
    user_id = target_id or actor.user_id
    await lock_users(db, user_id)
    row = await profile_with_programme(db, user_id)
    creating_profile = row is None
    if row is None:
        row = UserProfile(user_id=user_id)
        db.add(row)
    changed_fields = {
        key
        for key, value in data.model_dump(exclude_unset=True).items()
        if creating_profile or getattr(row, key) != value
    }
    if "qualification_id" in data.model_fields_set:
        qualification = (
            await qualifications.get(db, data.qualification_id)
            if data.qualification_id
            else None
        )
        if data.qualification_id and (
            qualification is None or not qualification.is_active
        ):
            raise HTTPException(422, "Selected qualification is unavailable")
        row.qualification_id = qualification.id if qualification else None
        row.qualification_record = qualification
    changes(
        row,
        {
            key: value
            for key, value in data.model_dump(exclude_unset=True).items()
            if key != "qualification_id"
        },
    )
    timestamp = now()
    creating_programme = row.programme_id is None
    if row.programme_id is None:
        row.programme_id = uuid.uuid4()
        row.programme_created_at = timestamp
        row.programme_updated_at = timestamp
    elif db.is_modified(row, include_collections=False):
        row.programme_updated_at = timestamp
    if not changed_fields and not creating_programme:
        return row
    await emit(
        db,
        actor,
        "volunteer_profile",
        row.programme_id,
        "UPDATED",
        recipient=user_id,
        data={"fields": sorted(changed_fields)},
        # The event ID is the programme record; name the person it belongs to.
        target=await account_snapshot(db, user_id),
        recorder=capture,
    )
    if creating_profile:
        return found(await profile_with_programme(db, user_id), "User profile")
    return row
