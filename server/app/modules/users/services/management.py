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
from app.modules.auth.services.account_link_tokens import token_for
from app.modules.auth.services.security import hash_password, hash_refresh_token
from app.modules.emails.schemas import EmailEnqueue
from app.modules.emails.services import EmailService
from app.modules.roles.models import UserRole
from app.modules.roles.repositories.roles import get_role
from app.modules.users.models import MaritalStatusCode, User, UserProfile, UserStatus
from app.modules.users.repositories.profile_lookups import validate_profile_lookups
from app.modules.users.repositories.users import (
    find_duplicate,
    find_user_by_cid,
    get_managed_user,
    get_volunteer_motivation,
    list_managed_users,
)
from app.modules.users.schemas import (
    AccessLinkRead,
    ManagedUserCreate,
    ManagedUserDetailRead,
    ManagedUserRead,
    ManagedUserUpdate,
    UserRoleRead,
)
from app.modules.users.services.profile_catalogs import (
    project_profiles,
    synchronize_profile,
)
from app.shared import PaginationMeta, PaginationParams


def managed_user_read(user: User) -> ManagedUserRead:
    now = datetime.now(UTC)
    profile = user.profile or UserProfile(user_id=user.id)
    permissions = sorted(
        {
            permission.permission.code
            for assignment in user.roles
            if assignment.role.is_active
            and (assignment.expires_at is None or assignment.expires_at > now)
            for permission in assignment.role.permissions
            if permission.permission.is_active
        }
    )
    return ManagedUserRead(
        id=user.id,
        email=user.email,
        status=user.status,
        full_name=profile.full_name
        or " ".join(
            name
            for name in (
                profile.first_name,
                profile.middle_name,
                profile.last_name,
            )
            if name
        )
        or None,
        cid=profile.cid,
        date_of_birth=profile.date_of_birth,
        gender=profile.gender,
        marital_status=(
            MaritalStatusCode(profile.marital_status.upper().replace(" ", "_"))
            if profile.marital_status
            else None
        ),
        phone=profile.phone,
        qualification=profile.qualification,
        country=profile.country,
        volunteer_term=profile.volunteer_term,
        organization=profile.organization,
        dzongkhag=profile.dzongkhag,
        gewog=profile.gewog,
        chiwog=None,
        roles=[
            UserRoleRead(id=item.role.id, code=item.role.code, name=item.role.name)
            for item in user.roles
        ],
        permissions=permissions,
        invitation_status=(
            "PENDING"
            if user.status == UserStatus.PENDING
            else "ACCEPTED"
            if user.email_verified_at is not None
            else "NOT_APPLICABLE"
        ),
        email_verified_at=user.email_verified_at,
        last_login_at=user.last_login_at,
        created_at=user.created_at,
        updated_at=user.updated_at,
    )


def apply_full_name(profile: UserProfile, name: str) -> None:
    profile.full_name = name
    # Dashboard collects a single name; synchronize the existing split-name API.
    first, separator, last = name.partition(" ")
    if len(first) <= 100 and len(last) <= 100:
        profile.first_name = first
        profile.middle_name = None
        profile.last_name = last if separator else None
    else:
        # Retain the full input losslessly; invitation users complete split names later.
        profile.first_name = None
        profile.middle_name = None
        profile.last_name = None


async def get_users(
    session: AsyncSession,
    pagination: PaginationParams,
    search: str | None,
    user_status: UserStatus | None,
    role_id: uuid.UUID | None,
    dzongkhag: str | None,
    organization: str | None,
    sort_by: str,
    sort_order: str,
    *,
    scoped_ids: list[uuid.UUID] | None = None,
) -> tuple[list[ManagedUserRead], PaginationMeta]:
    users, meta = await list_managed_users(
        session,
        pagination,
        search,
        user_status,
        role_id,
        dzongkhag,
        organization,
        sort_by,
        sort_order,
        scoped_ids=scoped_ids,
    )
    return await project_profiles(session, users, managed_user_read), meta


async def get_user(session: AsyncSession, user_id: uuid.UUID) -> ManagedUserDetailRead:
    user = await get_managed_user(session, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    projected = (await project_profiles(session, [user], managed_user_read))[0]
    return ManagedUserDetailRead(
        **projected.model_dump(),
        motivation=await get_volunteer_motivation(session, user_id),
    )


async def _issue_account_link(
    session: AsyncSession,
    user: User,
    purpose: Literal["INVITATION", "RECOVERY"],
    settings: Settings,
) -> AccessLinkRead:
    await invalidate_account_action_tokens(session, user.id)
    token_id = uuid.uuid4()
    raw_token = token_for(token_id, settings)
    session.add(
        AccountActionToken(
            id=token_id,
            user_id=user.id,
            token_hash=hash_refresh_token(raw_token),
            purpose=purpose,
            expires_at=datetime.now(UTC)
            + timedelta(hours=settings.account_action_token_hours),
        )
    )
    await session.flush()
    await EmailService(session).enqueue(
        EmailEnqueue(
            recipient_email=user.email,
            recipient_user_id=user.id,
            template_name="ACCOUNT_ACTION",
            context={"token_id": str(token_id)},
            idempotency_key=f"account-action:{token_id}",
        )
    )
    return AccessLinkRead(purpose=purpose, sent_to=user.email)


async def create_user(
    session: AsyncSession,
    data: ManagedUserCreate,
    assigned_by: User,
    settings: Settings,
) -> ManagedUserRead:
    duplicate = await find_duplicate(session, str(data.email), None)
    if duplicate is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Email already registered",
        )
    if data.cid is not None and await find_user_by_cid(session, data.cid) is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "CID already registered")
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
    lookup_error = await validate_profile_lookups(
        session,
        country=data.country,
        volunteer_term=data.volunteer_term,
        organization=data.organization,
        dzongkhag=data.dzongkhag,
        gewog=data.gewog,
        chiwog=data.chiwog,
    )
    if lookup_error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, lookup_error)
    user = User(
        email=str(data.email),
        # Username remains an internal legacy key for existing authentication code.
        # Invitation forms no longer ask people to invent one.
        username=f"invited_{uuid.uuid4().hex}",
        password_hash=await run_in_threadpool(hash_password, secrets.token_urlsafe(48)),
        status=UserStatus.PENDING,
    )
    user.profile = UserProfile(
        full_name=data.full_name,
        cid=data.cid,
        date_of_birth=data.date_of_birth,
        gender=data.gender,
        marital_status=data.marital_status.value.replace("_", " ")
        .title()
        .replace("Prefer Not To Say", "Prefer not to say"),
        phone=data.phone,
        qualification=data.qualification,
        bio=None,
    )
    apply_full_name(user.profile, data.full_name)
    user.roles.append(
        UserRole(role_id=role.id, role=role, assigned_by_user_id=assigned_by.id)
    )
    session.add(user)
    try:
        await session.flush()
        await synchronize_profile(session, user, data, actor=assigned_by, role=role)
        await _issue_account_link(session, user, "INVITATION", settings)
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Email or CID already registered"
        ) from exc
    except Exception:
        await session.rollback()
        raise
    return (await project_profiles(session, [user], managed_user_read))[0]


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
        None,
        exclude_user_id=user.id,
    )
    if duplicate is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Email already registered")
    if (
        data.cid is not None
        and await find_user_by_cid(session, data.cid, exclude_user_id=user.id)
        is not None
    ):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "CID already registered",
        )
    role = await get_role(session, data.role_id) if data.role_id else None
    if data.role_id and role is None:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Role ID does not exist"
        )
    if role is not None and not role.is_active:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "Selected role is inactive; activate it before assigning users",
        )
    lookup_error = await validate_profile_lookups(
        session,
        country=data.country,
        volunteer_term=data.volunteer_term,
        organization=data.organization,
        dzongkhag=data.dzongkhag,
        gewog=data.gewog,
        chiwog=data.chiwog,
    )
    if lookup_error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, lookup_error)
    if (
        role is not None
        and user.id == assigned_by.id
        and any(assignment.role.code == "ADMIN" for assignment in user.roles)
        and role.code != "ADMIN"
    ):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "You cannot remove your own administrator role",
        )

    user.email = str(data.email)
    apply_full_name(user.profile, data.full_name)
    user.profile.cid = data.cid
    user.profile.date_of_birth = data.date_of_birth
    user.profile.gender = data.gender
    user.profile.marital_status = (
        data.marital_status.value.replace("_", " ")
        .title()
        .replace("Prefer Not To Say", "Prefer not to say")
    )
    user.profile.phone = data.phone
    user.profile.qualification = data.qualification
    if role is not None:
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
        await synchronize_profile(
            session, user, data, actor=assigned_by, role=role, target=user.id
        )
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Email or CID already registered"
        ) from exc
    await session.refresh(user, attribute_names=["updated_at"])
    return (await project_profiles(session, [user], managed_user_read))[0]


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
    # `updated_at` is generated by PostgreSQL during the UPDATE. SQLAlchemy
    # expires that attribute after the commit; accessing it immediately while
    # serializing an async response otherwise triggers a lazy-load/MissingGreenlet
    # error even though the status change was already committed.
    await session.refresh(user, attribute_names=["updated_at"])
    return (await project_profiles(session, [user], managed_user_read))[0]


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


async def send_account_link(
    session: AsyncSession,
    user_id: uuid.UUID,
    purpose: Literal["INVITATION", "RECOVERY"],
    settings: Settings,
) -> AccessLinkRead:
    user = await get_managed_user(session, user_id, for_update=True)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    if user.status == UserStatus.DEACTIVATED:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Reactivate the account before sending an access link",
        )
    if purpose == "INVITATION" and user.status != UserStatus.PENDING:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Invitation links can only be sent to pending users",
        )
    if purpose == "RECOVERY" and user.status != UserStatus.ACTIVE:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Recovery links can only be sent to active users",
        )
    try:
        result = await _issue_account_link(session, user, purpose, settings)
        await session.commit()
    except Exception:
        await session.rollback()
        raise
    return result
