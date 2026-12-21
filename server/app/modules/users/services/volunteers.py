from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.modules.auth.services.security import hash_password
from app.modules.onboarding.services.audit_capture import record
from app.modules.roles.models import UserRole
from app.modules.roles.repositories.roles import get_default_role
from app.modules.users.models import User, UserProfile, UserStatus
from app.modules.users.repositories.users import find_duplicate
from app.modules.users.schemas import VolunteerRead, VolunteerRegister
from app.modules.users.services.usernames import (
    generated_username,
    is_username_conflict,
)


async def register_applicant(
    session: AsyncSession, data: VolunteerRegister
) -> VolunteerRead:
    if await find_duplicate(session, str(data.email), data.username):
        raise HTTPException(
            status.HTTP_409_CONFLICT, detail="Email or username already registered"
        )

    role_id = (await get_default_role(session)).id
    password_hash = await run_in_threadpool(hash_password, data.password)
    for attempt in range(5):
        user = User(
            email=str(data.email),
            username=data.username
            or generated_username(data.first_name, data.last_name),
            password_hash=password_hash,
            status=UserStatus.ACTIVE,
        )
        user.profile = UserProfile(
            first_name=data.first_name.strip(),
            last_name=data.last_name,
            date_of_birth=data.date_of_birth,
            gender=data.gender,
            phone=data.phone,
        )
        user.roles.append(UserRole(role_id=role_id))
        session.add(user)
        try:
            await session.flush()
            await record(
                session,
                actor_user_id=None,
                action="ACCOUNT_REGISTERED",
                entity_type="user",
                entity_id=user.id,
                changes={"after": {"status": user.status.value}},
            )
            await session.commit()
            break
        except IntegrityError as exc:
            await session.rollback()
            if data.username is None and is_username_conflict(exc):
                if attempt < 4:
                    continue
                raise HTTPException(
                    503, "Unable to assign a username. Please try registering again."
                ) from exc
            raise HTTPException(
                status.HTTP_409_CONFLICT, detail="Email or username already registered"
            ) from exc
    return VolunteerRead(
        id=user.id,
        email=user.email,
        username=user.username,
        status=user.status,
        first_name=user.profile.first_name or "",
        last_name=user.profile.last_name,
    )
