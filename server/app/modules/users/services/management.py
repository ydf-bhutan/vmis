import secrets
import uuid
from datetime import UTC, datetime, timedelta
from typing import Literal

from fastapi import HTTPException, status
from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.core.config import Settings
from app.modules.auth.models import AccountActionToken, AuthSession
from app.modules.auth.repositories.account_actions import (
    invalidate_account_action_tokens,
)
from app.modules.auth.services.security import hash_password, hash_refresh_token
from app.modules.roles.models import UserRole
from app.modules.roles.repositories.roles import get_role
from app.modules.users.models import User, UserProfile, UserStatus
from app.modules.users.repositories.users import (
    find_duplicate,
    get_managed_user,
    list_managed_users,
)
from app.modules.users.schemas import (
    AccessLinkRead,
    ManagedUserCreate,
    ManagedUserRead,
    ManagedUserUpdate,
    UserRoleRead,
)
from app.modules.users.services.email import send_account_link
from app.shared import PaginationMeta, PaginationParams


def duplicate_user_detail(user: User, email: str, username: str) -> str:
    conflicts: list[str] = []
    if user.email.lower() == email.lower():
        conflicts.append("email")
    if user.username.lower() == username.lower():
        conflicts.append("username")
    if len(conflicts) == 1:
        return f"{conflicts[0].capitalize()} already registered"
    return "Email and username already registered"


def managed_user_read(user: User) -> ManagedUserRead:
    return ManagedUserRead(
        id=user.id,
        email=user.email,
        username=user.username,
        status=user.status,
        first_name=user.profile.first_name,
        middle_name=user.profile.middle_name,
        last_name=user.profile.last_name,
        date_of_birth=user.profile.date_of_birth,
        gender=user.profile.gender,
        marital_status=user.profile.marital_status,
        phone=user.profile.phone,
        qualification=user.profile.qualification,
        country=user.profile.country,
        volunteer_term=user.profile.volunteer_term,
        organization=user.profile.organization,
        dzongkhag=user.profile.dzongkhag,
        gewog=user.profile.gewog,
        village=user.profile.village,
        reason_for_joining=user.profile.bio,
        roles=[
            UserRoleRead(id=item.role.id, code=item.role.code, name=item.role.name)
            for item in user.roles
        ],
        email_verified_at=user.email_verified_at,
        last_login_at=user.last_login_at,
        created_at=user.created_at,
        updated_at=user.updated_at,
    )


async def get_users(
    session: AsyncSession,
    pagination: PaginationParams,
    search: str | None,
    user_status: UserStatus | None,
    role_id: uuid.UUID | None,
    sort_by: str,
    sort_order: str,
) -> tuple[list[ManagedUserRead], PaginationMeta]:
    users, meta = await list_managed_users(
        session, pagination, search, user_status, role_id, sort_by, sort_order
    )
    return [managed_user_read(user) for user in users], meta


async def get_user(session: AsyncSession, user_id: uuid.UUID) -> ManagedUserRead:
    user = await get_managed_user(session, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    return managed_user_read(user)


async def _issue_account_link(
    session: AsyncSession,
    user: User,
    purpose: Literal["INVITATION", "RECOVERY"],
    settings: Settings,
) -> AccessLinkRead:
    await invalidate_account_action_tokens(session, user.id)
    raw_token = secrets.token_urlsafe(48)
    session.add(
        AccountActionToken(
            user_id=user.id,
            token_hash=hash_refresh_token(raw_token),
            purpose=purpose,
            expires_at=datetime.now(UTC)
            + timedelta(hours=settings.account_action_token_hours),
        )
    )
    await session.flush()
    await run_in_threadpool(send_account_link, settings, user.email, purpose, raw_token)
    return AccessLinkRead(purpose=purpose, sent_to=user.email)


async def create_user(
    session: AsyncSession,
    data: ManagedUserCreate,
    assigned_by: User,
    settings: Settings,
) -> ManagedUserRead:
    duplicate = await find_duplicate(session, str(data.email), data.username)
    if duplicate is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            duplicate_user_detail(duplicate, str(data.email), data.username),
        )
    role = await get_role(session, data.role_id)
    if role is None:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Role ID does not exist"
        )
    if not role.is_active:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "Selected role is inactive; activate it before assigning users",
        )
    user = User(
        email=str(data.email),
        username=data.username,
        password_hash=await run_in_threadpool(hash_password, secrets.token_urlsafe(48)),
        status=UserStatus.PENDING,
    )
    user.profile = UserProfile(
        first_name=data.first_name,
        middle_name=data.middle_name,
        last_name=data.last_name,
        date_of_birth=data.date_of_birth,
        gender=data.gender,
        marital_status=data.marital_status,
        phone=data.phone,
        qualification=data.qualification,
        country=data.country,
        volunteer_term=data.volunteer_term,
        organization=data.organization,
        dzongkhag=data.dzongkhag,
        gewog=data.gewog,
        village=data.village,
        bio=data.reason_for_joining,
    )
    user.roles.append(
        UserRole(role_id=role.id, role=role, assigned_by_user_id=assigned_by.id)
    )
    session.add(user)
    try:
        await session.flush()
        await _issue_account_link(session, user, "INVITATION", settings)
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Email or username already registered"
        ) from exc
    except Exception:
        await session.rollback()
        raise
    return managed_user_read(user)


async def update_user(
    session: AsyncSession,
    user_id: uuid.UUID,
    data: ManagedUserUpdate,
    assigned_by: User,
) -> ManagedUserRead:
    user = await get_managed_user(session, user_id, for_update=True)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    duplicate = await find_duplicate(
        session,
        str(data.email),
        data.username,
        exclude_user_id=user.id,
    )
    if duplicate is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            duplicate_user_detail(duplicate, str(data.email), data.username),
        )
    role = await get_role(session, data.role_id)
    if role is None:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Role ID does not exist"
        )
    if not role.is_active:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "Selected role is inactive; activate it before assigning users",
        )
    if (
        user.id == assigned_by.id
        and any(assignment.role.code == "ADMIN" for assignment in user.roles)
        and role.code != "ADMIN"
    ):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "You cannot remove your own administrator role",
        )

    user.email = str(data.email)
    user.username = data.username
    user.profile.first_name = data.first_name
    user.profile.middle_name = data.middle_name
    user.profile.last_name = data.last_name
    user.profile.date_of_birth = data.date_of_birth
    user.profile.gender = data.gender
    user.profile.marital_status = data.marital_status
    user.profile.phone = data.phone
    user.profile.qualification = data.qualification
    user.profile.country = data.country
    user.profile.volunteer_term = data.volunteer_term
    user.profile.organization = data.organization
    user.profile.dzongkhag = data.dzongkhag
    user.profile.gewog = data.gewog
    user.profile.village = data.village
    user.profile.bio = data.reason_for_joining
    current_assignment = next(
        (assignment for assignment in user.roles if assignment.role_id == role.id), None
    )
    user.roles = [
        current_assignment
        or UserRole(
            role_id=role.id,
            role=role,
            assigned_by_user_id=assigned_by.id,
        )
    ]
    user.updated_at = datetime.now(UTC)
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Email or username already registered"
        ) from exc
    await session.refresh(user, attribute_names=["updated_at"])
    return managed_user_read(user)


async def set_user_status(
    session: AsyncSession,
    user_id: uuid.UUID,
    new_status: UserStatus,
    current_user: User,
) -> ManagedUserRead:
    user = await get_managed_user(session, user_id, for_update=True)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    if user.id == current_user.id and new_status == UserStatus.DEACTIVATED:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "You cannot deactivate your own account"
        )
    user.status = new_status
    if new_status == UserStatus.DEACTIVATED:
        await session.execute(
            update(AuthSession)
            .where(AuthSession.user_id == user.id, AuthSession.revoked_at.is_(None))
            .values(revoked_at=datetime.now(UTC))
        )
    await session.commit()
    return managed_user_read(user)


async def resend_account_link(
    session: AsyncSession, user_id: uuid.UUID, settings: Settings
) -> AccessLinkRead:
    user = await get_managed_user(session, user_id, for_update=True)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    if user.status == UserStatus.DEACTIVATED:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Reactivate the account before sending an access link",
        )
    purpose: Literal["INVITATION", "RECOVERY"] = (
        "INVITATION" if user.status == UserStatus.PENDING else "RECOVERY"
    )
    try:
        result = await _issue_account_link(session, user, purpose, settings)
        await session.commit()
    except Exception:
        await session.rollback()
        raise
    return result
