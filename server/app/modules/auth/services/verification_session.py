"""Password-proven, short-lived credentials usable only for email verification."""

import hashlib
import uuid
from datetime import UTC, datetime, timedelta

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.modules.onboarding.services.common import WorkflowActor
from app.modules.permissions.services.authorization import bearer, get_current_user
from app.modules.users.models import User, UserStatus


def create_verification_session(user: User, settings: Settings) -> str:
    timestamp = datetime.now(UTC)
    return jwt.encode(
        {
            "sub": str(user.id),
            "typ": "email_verification",
            "iss": settings.jwt_issuer,
            "iat": timestamp.timestamp(),
            "exp": timestamp + timedelta(minutes=15),
            "email": hashlib.sha256(user.email.encode()).hexdigest(),
            "pwd": user.password_changed_at.timestamp()
            if user.password_changed_at
            else None,
        },
        settings.jwt_secret_key,
        algorithm="HS256",
    )


async def get_verification_actor(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> WorkflowActor:
    if credentials is None:
        raise HTTPException(401, "Sign in to continue email verification")
    user: User | None = None
    try:
        claims = jwt.decode(
            credentials.credentials,
            settings.jwt_secret_key,
            algorithms=["HS256"],
            issuer=settings.jwt_issuer,
            options={"require": ["sub", "typ", "iss", "exp", "iat"]},
        )
        if claims["typ"] == "access":
            user = await get_current_user(credentials, db, settings)
        elif claims["typ"] == "email_verification":
            user = await db.get(User, uuid.UUID(claims["sub"]))
            if (
                user is None
                or user.status != UserStatus.ACTIVE
                or user.deleted_at is not None
                or claims.get("email")
                != hashlib.sha256(user.email.encode()).hexdigest()
                or claims.get("pwd")
                != (
                    user.password_changed_at.timestamp()
                    if user.password_changed_at
                    else None
                )
            ):
                raise HTTPException(
                    401, "Email verification session expired. Sign in again."
                )
        else:
            raise HTTPException(401, "Invalid verification credential")
    except (jwt.InvalidTokenError, ValueError, TypeError, KeyError) as error:
        raise HTTPException(
            401, "Email verification session expired. Sign in again."
        ) from error
    assert user is not None
    return WorkflowActor(
        user.id, frozenset(), frozenset(), user.email_verified_at is not None
    )
