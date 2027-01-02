import secrets
import uuid
from datetime import UTC, datetime, timedelta
from typing import Literal

from fastapi import HTTPException, Request, status
from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.core.config import Settings
from app.core.rate_limit import admit_identity
from app.modules.audit.services.capture import capture
from app.modules.auth.models import AuthSession
from app.modules.auth.repositories.account_actions import (
    invalidate_account_action_tokens,
)
from app.modules.auth.services.account_links import queue_account_link
from app.modules.auth.services.account_notices import (
    has_joined,
    queue_account_notice,
)
from app.modules.auth.services.security import hash_password
from app.modules.notifications.schemas.notification import NotificationSend
from app.modules.notifications.services.notifications import NotificationService
from app.modules.permissions.catalog import exceeds
from app.modules.permissions.repositories.permissions import (
    get_user_permission_codes,
    user_has_active_role,
)
from app.modules.roles.models import Role, UserRole
from app.modules.roles.repositories.roles import assign_account_role, get_role
from app.modules.users.models import User, UserProfile, UserStatus
from app.modules.users.repositories.users import (
    find_duplicate,
    get_managed_user,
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
from app.modules.users.services.administrators import (
    lock_managed_account,
    require_another_administrator,
)
from app.modules.users.services.usernames import generated_username
from app.shared import PaginationMeta, PaginationParams

COORDINATOR_ROLES = {"CLUSTER_COORDINATOR", "DZONGKHAG_COORDINATOR"}


async def require_assignable_role(
    session: AsyncSession, actor: User, role: Role
) -> None:
    if role.code in COORDINATOR_ROLES:
        raise HTTPException(422, "Use coordinator appointments to assign this role")
    if role.code == "VOLUNTEER":
        raise HTTPException(422, "Approve a volunteer application to assign this role")
    if role.code == "ADMIN" and not await user_has_active_role(
        session, actor.id, "ADMIN"
    ):
        raise HTTPException(
            403, "Only an administrator can assign the administrator role"
        )
    permissions = await get_user_permission_codes(session, actor.id)
    if exceeds((grant.permission.code for grant in role.permissions), permissions):
        raise HTTPException(403, "You can assign only roles whose permissions you hold")


async def require_account_management(
    session: AsyncSession, actor: User, user: User
) -> None:
    if user.id == actor.id or await user_has_active_role(session, actor.id, "ADMIN"):
        return
    if any(assignment.role.code == "ADMIN" for assignment in user.roles):
        raise HTTPException(
            403, "Only an administrator can manage administrator accounts"
        )
    if any(assignment.role.code in COORDINATOR_ROLES for assignment in user.roles):
        from app.modules.users.services.management_scope import is_limited

        # Coordinators may hold the same permissions, but do not manage each other.
        if await is_limited(session, actor):
            raise HTTPException(
                403, "Only an administrator can manage coordinator accounts"
            )
    target_permissions = await get_user_permission_codes(session, user.id)
    if exceeds(target_permissions, await get_user_permission_codes(session, actor.id)):
        raise HTTPException(403, "You can manage only accounts within your own access")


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
                profile.last_name,
            )
            if name
        )
        or None,
        username=user.username,
        avatar_file_id=profile.profile_image_file_id,
        first_name=profile.first_name,
        last_name=profile.last_name,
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
        profile.last_name = last if separator else None
    else:
        # Retain the full input losslessly; invitation users complete split names later.
        profile.first_name = None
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
    return [managed_user_read(user) for user in users], meta


async def get_user(session: AsyncSession, user_id: uuid.UUID) -> ManagedUserDetailRead:
    user = await get_managed_user(session, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    return ManagedUserDetailRead(**managed_user_read(user).model_dump())


async def _issue_account_link(
    session: AsyncSession,
    user: User,
    purpose: Literal["INVITATION", "RECOVERY"],
    settings: Settings,
) -> AccessLinkRead:
    await invalidate_account_action_tokens(session, user.id)
    await queue_account_link(
        session,
        user,
        purpose,
        settings,
        timedelta(hours=settings.account_action_token_hours),
    )
    return AccessLinkRead(purpose=purpose, sent_to=user.email)


async def create_user(
    session: AsyncSession,
    data: ManagedUserCreate,
    assigned_by: User,
    settings: Settings,
) -> ManagedUserRead:
    from app.modules.users.services.management_scope import require_write

    if await find_duplicate(session, str(data.email), data.username):
        raise HTTPException(409, "Email or username already registered")
    role = await get_role(session, data.role_id)
    if role is None or not role.is_active:
        raise HTTPException(422, "Selected role is unavailable")
    # New accounts have no programme geography. Area-limited administrators may
    # manage existing in-scope accounts, but cannot invent scope while inviting.
    await require_assignable_role(session, assigned_by, role)
    await require_write(session, assigned_by, role, None)
    user = User(
        email=str(data.email),
        username=data.username or generated_username(data.first_name, data.last_name),
        password_hash=await run_in_threadpool(hash_password, secrets.token_urlsafe(48)),
        status=UserStatus.PENDING,
    )
    user.profile = UserProfile(
        first_name=data.first_name,
        last_name=data.last_name,
    )
    user.roles.append(
        UserRole(role_id=role.id, role=role, assigned_by_user_id=assigned_by.id)
    )
    session.add(user)
    try:
        await session.flush()
        await _issue_account_link(session, user, "INVITATION", settings)
        await capture(
            session,
            actor_user_id=assigned_by.id,
            action="CREATED",
            entity_type="user_account",
            entity_id=user.id,
            changes={"after": {"status": user.status.value, "roles": [role.code]}},
        )
        await session.commit()
    except IntegrityError as error:
        await session.rollback()
        raise HTTPException(409, "Email or username already registered") from error
    return managed_user_read(user)


async def _tell_role_changed(session: AsyncSession, user: User, role: Role) -> None:
    """Access changed, so this cannot be turned off. Skips people yet to join."""
    await NotificationService(session).send(
        NotificationSend(
            type="ROLE_CHANGED",
            title="Your VMIS role has changed",
            body=f"An administrator changed your VMIS role to {role.name}.",
            recipient_ids=[user.id],
            # A new address may belong to someone else until it is confirmed.
            channels=["IN_APP", "EMAIL"] if user.email_verified_at else ["IN_APP"],
            action_path="/dashboard",
            idempotency_key=f"role-changed:{user.id}:{uuid.uuid4()}",
        )
    )


async def update_user(
    session: AsyncSession,
    user_id: uuid.UUID,
    data: ManagedUserUpdate,
    assigned_by: User,
    settings: Settings,
) -> ManagedUserRead:
    from app.modules.users.services.management_scope import require_write

    await lock_managed_account(session, assigned_by, user_id)
    user = await get_managed_user(session, user_id, for_update=True)
    if user is None:
        raise HTTPException(404, "User not found")
    await require_account_management(session, assigned_by, user)
    if await find_duplicate(
        session, str(data.email), data.username, exclude_user_id=user.id
    ):
        raise HTTPException(409, "Email or username already registered")
    role = await get_role(session, data.role_id) if data.role_id else None
    if data.role_id and (role is None or not role.is_active):
        raise HTTPException(422, "Selected role is unavailable")
    profile = user.profile
    if profile is None:
        profile = user.profile = UserProfile(user_id=user.id)
    await require_write(session, assigned_by, role, profile.location_id, target=user.id)
    if (
        role
        and user.id == assigned_by.id
        and any(a.role.code == "ADMIN" for a in user.roles)
        and role.code != "ADMIN"
    ):
        raise HTTPException(409, "You cannot remove your own administrator role")
    previous_username = user.username
    before = {
        "email": user.email,
        "name": profile.full_name
        or " ".join(filter(None, [profile.first_name, profile.last_name])),
        "roles": sorted(assignment.role.code for assignment in user.roles),
    }
    # An address nobody confirmed may belong to a stranger, so it is not told.
    replaced = (
        user.email
        if user.email != str(data.email) and user.email_verified_at is not None
        else None
    )
    email_changed = user.email != str(data.email)
    if email_changed:
        # A mistyped address could never be verified, so nobody could sign in.
        await require_another_administrator(
            session, user.id, "changing this email address"
        )
        user.email_verified_at = None
        user.auth_version = (user.auth_version or 0) + 1
        await session.execute(
            update(AuthSession)
            .where(AuthSession.user_id == user.id, AuthSession.revoked_at.is_(None))
            .values(revoked_at=datetime.now(UTC))
        )
        await invalidate_account_action_tokens(session, user.id)
    user.email = str(data.email)
    if data.username:
        user.username = data.username
    profile.first_name, profile.last_name = (
        data.first_name,
        data.last_name,
    )
    profile.full_name = None
    new_role = None
    if role and all(assignment.role_id != role.id for assignment in user.roles):
        if any(assignment.role.code == "VOLUNTEER" for assignment in user.roles):
            raise HTTPException(
                409, "Volunteer role changes are managed through programme workflows"
            )
        if any(assignment.role.code in COORDINATOR_ROLES for assignment in user.roles):
            raise HTTPException(
                409, "End the coordinator's appointments before changing their role"
            )
        await require_assignable_role(session, assigned_by, role)
        await require_another_administrator(session, user.id, "changing this role")
        await assign_account_role(session, user.id, role, assigned_by=assigned_by.id)
        new_role = role
    user.updated_at = datetime.now(UTC)
    after = {
        "email": user.email,
        "name": " ".join(filter(None, [profile.first_name, profile.last_name])),
        "roles": [role.code]
        if role and role.code not in before["roles"]
        else before["roles"],
    }
    try:
        await session.flush()
        fields = [key for key in before if before[key] != after[key]]
        if previous_username != user.username:
            fields.append("username")
        if fields:
            await capture(
                session,
                actor_user_id=assigned_by.id,
                action="UPDATED",
                entity_type="user_account",
                entity_id=user.id,
                changes={"before": before, "after": after, "fields": sorted(fields)},
            )
        if replaced:
            await queue_account_notice(session, user, "EMAIL_REPLACED", email=replaced)
        if email_changed and user.status == UserStatus.PENDING:
            # The link sent to the old address no longer works.
            await _issue_account_link(session, user, "INVITATION", settings)
        if (
            user.username != previous_username
            and user.id != assigned_by.id
            and user.email_verified_at is not None
        ):
            await queue_account_notice(session, user, "USERNAME_CHANGED")
        if new_role is not None and user.id != assigned_by.id:
            await _tell_role_changed(session, user, new_role)
        await session.commit()
    except IntegrityError as error:
        await session.rollback()
        raise HTTPException(409, "Email or username already registered") from error
    return managed_user_read(user)


async def set_user_status(
    session: AsyncSession,
    user_id: uuid.UUID,
    new_status: UserStatus,
    current_user: User,
) -> ManagedUserRead:
    await lock_managed_account(session, current_user, user_id)
    user = await get_managed_user(session, user_id, for_update=True)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    await require_account_management(session, current_user, user)
    if user.id == current_user.id and new_status == UserStatus.DEACTIVATED:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "You cannot deactivate your own account"
        )
    if new_status == UserStatus.DEACTIVATED:
        await require_another_administrator(
            session, user.id, "deactivating this account"
        )
    previous = user.status
    user.status = new_status
    if new_status == UserStatus.DEACTIVATED:
        await session.execute(
            update(AuthSession)
            .where(AuthSession.user_id == user.id, AuthSession.revoked_at.is_(None))
            .values(revoked_at=datetime.now(UTC))
        )
    if previous != new_status:
        await capture(
            session,
            actor_user_id=current_user.id,
            action="ACCOUNT_STATUS_UPDATED",
            entity_type="user_account",
            entity_id=user.id,
            changes={
                "before": {"status": previous.value},
                "after": {"status": new_status.value},
            },
        )
        if has_joined(user):
            if new_status == UserStatus.DEACTIVATED:
                await queue_account_notice(session, user, "DEACTIVATED")
            elif previous == UserStatus.DEACTIVATED:
                await queue_account_notice(session, user, "REACTIVATED")
    await session.commit()
    # `updated_at` is generated by PostgreSQL during the UPDATE. SQLAlchemy
    # expires that attribute after the commit; accessing it immediately while
    # serializing an async response otherwise triggers a lazy-load/MissingGreenlet
    # error even though the status change was already committed.
    await session.refresh(user, attribute_names=["updated_at"])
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


async def send_account_link(
    session: AsyncSession,
    user_id: uuid.UUID,
    purpose: Literal["INVITATION", "RECOVERY"],
    settings: Settings,
    request: Request | None = None,
    *,
    actor_id: uuid.UUID | None = None,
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
    # One link per recipient per minute, whichever administrator sends it.
    await admit_identity(request, "account_link", str(user.id))
    try:
        result = await _issue_account_link(session, user, purpose, settings)
        await capture(
            session,
            actor_user_id=actor_id,
            action="ACCOUNT_LINK_QUEUED",
            entity_type="user",
            entity_id=user.id,
            changes={"type": purpose},
        )
        await session.commit()
    except Exception:
        await session.rollback()
        raise
    return result
