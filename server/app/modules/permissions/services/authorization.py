import uuid
from typing import cast

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import InvalidTokenError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.rate_limit import admit_actor
from app.db.session import get_db
from app.modules.auth.services.security import decode_access_token
from app.modules.permissions.repositories import get_user_permission_codes
from app.modules.users.models import User, UserStatus

bearer = HTTPBearer(auto_error=False)


async def has_permission(
    session: AsyncSession, user_id: uuid.UUID, permission_code: str
) -> bool:
    return permission_code in await get_user_permission_codes(session, user_id)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    session: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
    request: Request = cast(Request, None),
) -> User:
    if credentials is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Missing bearer token")
    try:
        user_id = decode_access_token(credentials.credentials, settings)
    except (InvalidTokenError, ValueError) as exc:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, "Invalid bearer token"
        ) from exc
    user = await session.get(User, user_id)
    if (
        user is None
        or user.status != UserStatus.ACTIVE
        or user.deleted_at is not None
        or user.email_verified_at is None
    ):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid bearer token")
    try:
        decode_access_token(
            credentials.credentials,
            settings,
            password_changed_at=user.password_changed_at,
            validate_password_version=True,
            auth_version=user.auth_version or 0,
        )
    except (InvalidTokenError, ValueError) as exc:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, "Invalid bearer token"
        ) from exc
    if request is not None:
        request.state.audit_actor_id = user.id
    await admit_actor(request, str(user.id))
    return user


def require_permission(permission_code: str):
    async def dependency(
        user: User = Depends(get_current_user),
        session: AsyncSession = Depends(get_db),
    ) -> User:
        if not await has_permission(session, user.id, permission_code):
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                f"Insufficient permissions: requires {permission_code}",
            )
        return user

    return dependency
