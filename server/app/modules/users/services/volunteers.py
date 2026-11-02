from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.modules.auth.services.security import hash_password
from app.modules.roles.models import Role, UserRole
from app.modules.roles.repositories.roles import get_volunteer_role
from app.modules.users.models import User, UserProfile, UserStatus
from app.modules.users.repositories.users import find_duplicate
from app.modules.users.schemas import VolunteerRead, VolunteerRegister
from app.modules.users.services.usernames import (
    generated_username,
    is_username_conflict,
)


async def register_volunteer(
    session: AsyncSession, data: VolunteerRegister
) -> VolunteerRead:
    return await _register_account(session, data, applicant=False)


async def register_applicant(
    session: AsyncSession, data: VolunteerRegister
) -> VolunteerRead:
    return await _register_account(session, data, applicant=True)


async def _register_account(
    session: AsyncSession, data: VolunteerRegister, *, applicant: bool
) -> VolunteerRead:
    if await find_duplicate(session, str(data.email), data.username):
        raise HTTPException(
            status.HTTP_409_CONFLICT, detail="Email or username already registered"
        )

    if applicant:
        role = await session.scalar(
            select(Role).where(Role.code == "APPLICANT", Role.is_active.is_(True))
        )
        if role is None:
            raise HTTPException(
                503, "Applicant role must be seeded before registration"
            )
    else:
        role = await get_volunteer_role(session)
    role_id = role.id
    password_hash = await run_in_threadpool(hash_password, data.password)
    for attempt in range(5):
        user = User(
            email=str(data.email),
            username=data.username
            or generated_username(data.first_name, data.middle_name, data.last_name),
            password_hash=password_hash,
            status=UserStatus.ACTIVE,
        )
        user.profile = UserProfile(
            first_name=data.first_name.strip(),
            middle_name=data.middle_name,
            last_name=data.last_name,
            date_of_birth=data.date_of_birth,
            gender=data.gender,
            phone=data.phone,
        )
        user.roles.append(UserRole(role_id=role_id))
        session.add(user)
        try:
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
        middle_name=user.profile.middle_name,
        last_name=user.profile.last_name,
    )
