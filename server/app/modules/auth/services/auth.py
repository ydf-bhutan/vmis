import hmac
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException, Request, status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.core.config import Settings
from app.core.rate_limit import admit_identity, canonical_client_ip
from app.modules.audit.services.capture import capture
from app.modules.auth.models import AccountActionToken, AuthSession
from app.modules.auth.repositories.account_actions import (
    get_account_action_token_for_update,
)
from app.modules.auth.repositories.sessions import get_refresh_session_for_update
from app.modules.auth.services.account_notices import queue_account_notice
from app.modules.auth.services.mfa import enabled, issue_challenge
from app.modules.auth.services.password_attempts import (
    check_locked_password,
    invalid_credentials,
    reset_password_attempts,
)
from app.modules.auth.services.security import (
    DUMMY_PASSWORD_HASH,
    create_access_token,
    hash_password,
    hash_refresh_token,
    new_refresh_token,
    next_refresh_token,
    verify_password,
)
from app.modules.users.models import User, UserStatus
from app.modules.users.repositories.users import (
    get_user_by_email_for_update,
    get_user_by_id,
)

# How long a replaced refresh token can still fetch its replacement. Covers a page
# reloaded, or a second tab, while the first response was on its way.
REFRESH_GRACE = timedelta(seconds=60)


def invalid_session() -> HTTPException:
    return HTTPException(
        status.HTTP_401_UNAUTHORIZED, "Invalid or expired refresh session"
    )


def client_ip(request: Request) -> str | None:
    return canonical_client_ip(request)


async def authenticate_password(
    session: AsyncSession,
    email: str,
    password: str,
    request: Request,
) -> User:
    email = email.lower()
    await admit_identity(request, "password_account", email)
    user = await get_user_by_email_for_update(session, email)
    if user is None or user.status != UserStatus.ACTIVE or user.deleted_at is not None:
        if user is not None:
            await session.rollback()
        await run_in_threadpool(verify_password, password, DUMMY_PASSWORD_HASH)
        raise invalid_credentials()
    await check_locked_password(session, user, password, public=True)
    request.state.audit_actor_id = user.id
    return user


async def login(
    session: AsyncSession,
    email: str,
    password: str,
    request: Request,
    settings: Settings,
) -> tuple[str, str] | str:
    user = await authenticate_password(session, email, password, request)
    if user.email_verified_at is None:
        await session.commit()
        raise HTTPException(
            403,
            {
                "code": "EMAIL_VERIFICATION_REQUIRED",
                "message": "Verify your email address before signing in.",
            },
        )
    if enabled(user):
        # A verified password clears only the password failure budget even
        # if the second factor is currently locked or unavailable.
        try:
            challenge = issue_challenge(user, settings)
        except HTTPException as error:
            await session.commit()
            if error.status_code == 429:
                raise invalid_credentials() from None
            raise
        await session.commit()
        return challenge
    tokens = await create_login_session(session, user, request, settings)
    await session.commit()
    return tokens


async def create_login_session(
    session: AsyncSession,
    user: User,
    request: Request,
    settings: Settings,
    *,
    factor_verified: bool = False,
    audit_action: str = "SIGN_IN",
) -> tuple[str, str]:
    """Stage a verified login in the caller's locked user transaction."""
    if (
        (enabled(user) and not factor_verified)
        or user.email_verified_at is None
        or user.deleted_at is not None
        or user.status != UserStatus.ACTIVE
    ):
        raise invalid_credentials()
    now = datetime.now(UTC)
    refresh = new_refresh_token()
    session.add(
        AuthSession(
            user_id=user.id,
            token_hash=hash_refresh_token(refresh),
            ip_address=client_ip(request),
            user_agent=request.headers.get("user-agent", "")[:255],
            expires_at=now + timedelta(days=settings.refresh_token_days),
        )
    )
    user.last_login_at = now
    await capture(
        session,
        actor_user_id=user.id,
        action=audit_action,
        entity_type="user",
        entity_id=user.id,
    )
    return create_access_token(
        user.id,
        settings,
        password_changed_at=user.password_changed_at,
        auth_version=user.auth_version or 0,
    ), refresh


async def rotate_refresh(
    session: AsyncSession,
    token: str,
    settings: Settings,
    *,
    request: Request | None = None,
) -> tuple[str, str]:
    """Replace a refresh token, or return the same replacement again.

    The replaced token works for REFRESH_GRACE or until its replacement is used,
    whichever comes first. It never creates a second replacement.
    """
    token_hash = hash_refresh_token(token)
    auth_session = await get_refresh_session_for_update(session, token_hash)
    # Read the time after waiting for another request to release the session.
    now = datetime.now(UTC)
    if (
        auth_session is None
        or auth_session.revoked_at
        or auth_session.expires_at <= now
    ):
        raise invalid_session()
    user = await get_user_by_id(session, auth_session.user_id)
    if (
        user is None
        or user.status != UserStatus.ACTIVE
        or user.deleted_at is not None
        or user.email_verified_at is None
    ):
        raise invalid_session()
    refresh = next_refresh_token(token, settings)
    refresh_hash = hash_refresh_token(refresh)
    repeated = not hmac.compare_digest(auth_session.token_hash, token_hash)
    if repeated and (
        auth_session.rotated_at is None
        or now - auth_session.rotated_at >= REFRESH_GRACE
        or not hmac.compare_digest(auth_session.token_hash, refresh_hash)
    ):
        raise invalid_session()
    await admit_identity(request, "refresh_actor", str(user.id))
    if not repeated:
        auth_session.previous_token_hash = token_hash
        auth_session.token_hash = refresh_hash
        auth_session.rotated_at = now
    await session.commit()
    return create_access_token(
        user.id,
        settings,
        password_changed_at=user.password_changed_at,
        auth_version=user.auth_version or 0,
    ), refresh


async def revoke_refresh(session: AsyncSession, token: str) -> None:
    auth_session = await get_refresh_session_for_update(
        session, hash_refresh_token(token)
    )
    if auth_session is not None and auth_session.revoked_at is None:
        auth_session.revoked_at = datetime.now(UTC)
        await capture(
            session,
            actor_user_id=auth_session.user_id,
            action="SESSION_REVOKED",
            entity_type="user",
            entity_id=auth_session.user_id,
        )
        await session.commit()


async def set_password_from_account_token(
    session: AsyncSession,
    raw_token: str,
    password: str,
    *,
    request: Request | None = None,
) -> None:
    token_hash = hash_refresh_token(raw_token)
    action = await session.scalar(
        select(AccountActionToken).where(AccountActionToken.token_hash == token_hash)
    )
    now = datetime.now(UTC)
    if action is None or action.used_at is not None or action.expires_at <= now:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "Invalid or expired account token"
        )
    # Match self-service change/deletion lock order: user, then credentials.
    user = await session.scalar(
        select(User)
        .where(User.id == action.user_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if user is None or user.status == UserStatus.DEACTIVATED:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "Invalid or expired account token"
        )
    action = await get_account_action_token_for_update(session, token_hash)
    now = datetime.now(UTC)
    if action is None or action.used_at is not None or action.expires_at <= now:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "Invalid or expired account token"
        )
    await admit_identity(request, "reset_actor", str(user.id))
    user.password_hash = await run_in_threadpool(hash_password, password)
    user.password_changed_at = now
    reset_password_attempts(user)
    if action.purpose == "INVITATION":
        user.status = UserStatus.ACTIVE
        user.email_verified_at = user.email_verified_at or now
    action.used_at = now
    await session.execute(
        update(AccountActionToken)
        .where(
            AccountActionToken.user_id == user.id, AccountActionToken.used_at.is_(None)
        )
        .values(used_at=now)
    )
    await session.execute(
        update(AuthSession)
        .where(AuthSession.user_id == user.id, AuthSession.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    await capture(
        session,
        actor_user_id=user.id,
        action="INVITATION_ACCEPTED"
        if action.purpose == "INVITATION"
        else "PASSWORD_RESET",
        entity_type="user",
        entity_id=user.id,
        changes={"sessions_revoked": True},
    )
    if action.purpose == "RECOVERY":
        await queue_account_notice(session, user, "PASSWORD_CHANGED")
    await session.commit()
