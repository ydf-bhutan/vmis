import base64
import hashlib
import hmac
import secrets
import uuid
from datetime import UTC, datetime, timedelta

import jwt
from pwdlib import PasswordHash

from app.core.config import Settings

password_hasher = PasswordHash.recommended()
DUMMY_PASSWORD_HASH = password_hasher.hash("dummy-password-for-unknown-user")
REFRESH_COOKIE_NAME = "vmis_refresh"


def hash_password(password: str) -> str:
    return password_hasher.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    return password_hasher.verify(password, hashed_password)


def new_refresh_token() -> str:
    return secrets.token_urlsafe(48)


def next_refresh_token(token: str, settings: Settings) -> str:
    """Derive a token's replacement, so asking again returns the same one."""
    digest = hmac.new(
        settings.jwt_secret_key.encode("utf-8"),
        b"vmis-refresh-rotation:" + token.encode("utf-8"),
        hashlib.sha512,
    ).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


def hash_refresh_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_access_token(
    user_id: uuid.UUID,
    settings: Settings,
    *,
    password_changed_at: datetime | None = None,
    auth_version: int = 0,
) -> str:
    now = datetime.now(UTC)
    return jwt.encode(
        {
            "sub": str(user_id),
            "typ": "access",
            "ver": auth_version,
            "iss": settings.jwt_issuer,
            "iat": now.timestamp(),
            "pwd_changed_at": password_changed_at.timestamp()
            if password_changed_at
            else None,
            "exp": now + timedelta(minutes=settings.access_token_minutes),
        },
        settings.jwt_secret_key,
        algorithm="HS256",
    )


def decode_access_token(
    token: str,
    settings: Settings,
    *,
    password_changed_at: datetime | None = None,
    validate_password_version: bool = False,
    auth_version: int = 0,
) -> uuid.UUID:
    claims = jwt.decode(
        token,
        settings.jwt_secret_key,
        algorithms=["HS256"],
        issuer=settings.jwt_issuer,
        options={"require": ["sub", "typ", "iss", "exp", "iat"]},
    )
    if claims["typ"] != "access":
        raise jwt.InvalidTokenError("Wrong token type")
    if validate_password_version:
        if claims.get("ver", 0) != auth_version:
            raise jwt.InvalidTokenError("Account credential version changed")
        version = password_changed_at.timestamp() if password_changed_at else None
        if "pwd_changed_at" in claims and claims["pwd_changed_at"] != version:
            raise jwt.InvalidTokenError("Password credential version changed")
        if (
            password_changed_at
            and float(claims["iat"]) < password_changed_at.timestamp()
        ):
            raise jwt.InvalidTokenError("Password changed after token was issued")
    return uuid.UUID(claims["sub"])
