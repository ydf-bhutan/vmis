import ipaddress
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException, Request, status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.core.config import Settings
from app.modules.auth.models import AccountActionToken, AuthSession
from app.modules.auth.repositories.account_actions import (
    get_account_action_token_for_update,
)
from app.modules.auth.repositories.sessions import get_refresh_session_for_update
from app.modules.auth.services.mfa import enabled, issue_challenge
from app.modules.auth.services.security import (
    DUMMY_PASSWORD_HASH,
    create_access_token,
    hash_password,
    hash_refresh_token,
    new_refresh_token,
    verify_password,
)
from app.modules.users.models import User, UserStatus
from app.modules.users.repositories.users import (
    get_user_by_email_for_update,
    get_user_by_id,
)

INVALID_CREDENTIALS = HTTPException(
    status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials"
)
INVALID_SESSION = HTTPException(
    status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired refresh session"
)


def client_ip(request: Request) -> str | None:
    if request.client is None:
        return None
    try:
        return str(ipaddress.ip_address(request.client.host))
    except ValueError:
        return None


async def authenticate_password(
    session: AsyncSession,
    email: str,
    password: str,
    request: Request,
    settings: Settings,
) -> User:
    now = datetime.now(UTC)
    user = await get_user_by_email_for_update(session, email.lower())
    if user is None:
        await run_in_threadpool(verify_password, password, DUMMY_PASSWORD_HASH)
        raise INVALID_CREDENTIALS
    if user.status != UserStatus.ACTIVE or user.deleted_at is not None:
        await run_in_threadpool(verify_password, password, user.password_hash)
        raise INVALID_CREDENTIALS
    if user.locked_until and user.locked_until > now:
        raise INVALID_CREDENTIALS
    if not await run_in_threadpool(verify_password, password, user.password_hash):
        user.failed_login_attempts += 1
        if user.failed_login_attempts >= 5:
            user.locked_until = now + timedelta(minutes=15)
            user.failed_login_attempts = 0
        await session.commit()
        raise INVALID_CREDENTIALS

    user.failed_login_attempts = 0
    user.locked_until = None
    return user


async def login(
    session: AsyncSession,
    email: str,
    password: str,
    request: Request,
    settings: Settings,
) -> tuple[str, str] | str:
    user = await authenticate_password(session, email, password, request, settings)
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
        challenge = issue_challenge(user, settings)
        await session.commit()
        return challenge
    tokens = create_login_session(session, user, request, settings)
    await session.commit()
    return tokens


def create_login_session(
    session: AsyncSession,
    user: User,
    request: Request,
    settings: Settings,
    *,
    factor_verified: bool = False,
) -> tuple[str, str]:
    """Stage a verified login in the caller's locked user transaction."""
    if (
        (enabled(user) and not factor_verified)
        or user.email_verified_at is None
        or user.deleted_at is not None
        or user.status != UserStatus.ACTIVE
    ):
        raise INVALID_CREDENTIALS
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
    user.failed_login_attempts = 0
    user.locked_until = None
    user.last_login_at = now
    return create_access_token(
        user.id,
        settings,
        password_changed_at=user.password_changed_at,
        auth_version=user.auth_version or 0,
    ), refresh


async def rotate_refresh(
    session: AsyncSession, token: str, settings: Settings
) -> tuple[str, str]:
    now = datetime.now(UTC)
    auth_session = await get_refresh_session_for_update(
        session, hash_refresh_token(token)
    )
    if (
        auth_session is None
        or auth_session.revoked_at
        or auth_session.expires_at <= now
    ):
        raise INVALID_SESSION
    user = await get_user_by_id(session, auth_session.user_id)
    if (
        user is None
        or user.status != UserStatus.ACTIVE
        or user.deleted_at is not None
        or user.email_verified_at is None
    ):
        raise INVALID_SESSION
    refresh = new_refresh_token()
    auth_session.token_hash = hash_refresh_token(refresh)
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
        await session.commit()


async def set_password_from_account_token(
    session: AsyncSession, raw_token: str, password: str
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
    user.password_hash = await run_in_threadpool(hash_password, password)
    user.password_changed_at = now
    user.failed_login_attempts = 0
    user.locked_until = None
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
    await session.commit()
