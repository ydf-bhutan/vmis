"""Password-proven, short-lived credentials usable only for email verification."""

import hashlib
import uuid
from datetime import UTC, datetime, timedelta
from typing import cast

import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.rate_limit import admit_identity
from app.core.rate_limit_policies import VERIFICATION_ACTOR_ROUTES
from app.db.session import get_db
from app.modules.onboarding.services.common import WorkflowActor
from app.modules.permissions.services.authorization import bearer, get_current_user
from app.modules.users.models import User, UserStatus

VERIFICATION_COOKIE_NAME = "vmis_verification"
VERIFICATION_SECONDS = 900


def create_verification_session(
    user: User, settings: Settings, registration_intent: str = "volunteer"
) -> str:
    timestamp = datetime.now(UTC)
    return jwt.encode(
        {
            "sub": str(user.id),
            "typ": "email_verification",
            "iss": settings.jwt_issuer,
            "iat": timestamp.timestamp(),
            "exp": timestamp + timedelta(seconds=VERIFICATION_SECONDS),
            "ver": user.auth_version or 0,
            "intent": registration_intent,
            "email": hashlib.sha256(user.email.encode()).hexdigest(),
            "pwd": user.password_changed_at.timestamp()
            if user.password_changed_at
            else None,
        },
        settings.jwt_secret_key,
        algorithm="HS256",
    )


def verification_intent(token: str, settings: Settings) -> str:
    claims = jwt.decode(
        token, settings.jwt_secret_key, algorithms=["HS256"], issuer=settings.jwt_issuer
    )
    value = claims.get("intent", "volunteer")
    return value if value in {"cluster", "dzongkhag"} else "volunteer"


async def get_verification_actor(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
    request: Request = cast(Request, None),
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
            # Hold the user lock through confirmation/session creation so a
            # concurrent password/status change cannot race credential proof.
            user = await db.get(
                User,
                uuid.UUID(claims["sub"]),
                with_for_update=True,
                populate_existing=True,
            )
            if (
                user is None
                or user.status != UserStatus.ACTIVE
                or user.deleted_at is not None
                or claims.get("ver") != (user.auth_version or 0)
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
    if request is not None:
        policy = VERIFICATION_ACTOR_ROUTES.get(request.scope["path"].rstrip("/"))
        if policy:
            await admit_identity(request, policy, f"actor:{user.id}")
    return WorkflowActor(
        user.id, frozenset(), frozenset(), user.email_verified_at is not None
    )
