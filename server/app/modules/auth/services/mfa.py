"""Server-side authenticator enrollment and second-factor verification."""

import base64
import hashlib
import hmac
import io
import secrets
import time
import uuid
from datetime import UTC, datetime
from urllib.parse import quote, urlencode

import qrcode
from cryptography.fernet import Fernet, InvalidToken, MultiFernet
from fastapi import HTTPException, Request
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.rate_limit import admit_identity
from app.modules.audit.services.capture import capture
from app.modules.auth.models import AuthSession
from app.modules.auth.services.account_notices import queue_account_notice
from app.modules.onboarding.services.common import WorkflowActor, emit
from app.modules.users.models import User, UserStatus

CHALLENGE_SECONDS = 300
SETUP_SECONDS = 600
TOTP_FAILURE_CEILING = 50


def cipher(settings: Settings) -> MultiFernet:
    keys = settings.mfa_encryption_keys
    try:
        if keys and keys.get_secret_value().strip():
            return MultiFernet(
                [Fernet(key.strip()) for key in keys.get_secret_value().split(",")]
            )
    except (ValueError, TypeError):
        pass
    raise HTTPException(503, "Authenticator service is unavailable")


def enabled(user: User) -> bool:
    return bool((user.authenticator or {}).get("secret"))


def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def credential_stamp(user: User) -> str:
    return digest(f"{user.auth_version}:{user.password_hash}")


def otp(secret: str, step: int) -> str:
    mac = hmac.digest(base64.b32decode(secret), step.to_bytes(8, "big"), "sha1")
    index = mac[-1] & 15
    return f"{(int.from_bytes(mac[index : index + 4], 'big') & 0x7FFFFFFF) % 1_000_000:06d}"


def matching_step(secret: str, code: str, last: int, now: int) -> int | None:
    if len(code) != 6 or not code.isascii() or not code.isdecimal():
        return None
    step = now // 30
    for candidate in (step + 1, step, step - 1):
        if candidate > last and hmac.compare_digest(otp(secret, candidate), code):
            return candidate
    return None


async def lock_user(db: AsyncSession, user_id: uuid.UUID) -> User:
    user = await db.scalar(
        select(User)
        .where(User.id == user_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if (
        user is None
        or user.status != UserStatus.ACTIVE
        or user.deleted_at
        or not user.email_verified_at
    ):
        raise HTTPException(401, "Sign in again")
    return user


async def lock_current(db: AsyncSession, current: User) -> User:
    stamp = credential_stamp(current)
    user = await lock_user(db, current.id)
    if not hmac.compare_digest(stamp, credential_stamp(user)):
        raise HTTPException(401, "Sign in again")
    return user


def issue_challenge(user: User, settings: Settings) -> str:
    cipher(settings)
    state = dict(user.authenticator or {})
    now = int(time.time())
    check_lock(state, now)
    nonce = secrets.token_urlsafe(32)
    state.update(
        challenge=digest(nonce),
        challenge_until=now + CHALLENGE_SECONDS,
        challenge_stamp=credential_stamp(user),
    )
    user.authenticator = state
    return f"{user.id}.{nonce}"


def check_lock(state: dict, now: int) -> None:
    if state.get("locked_until", 0) > now:
        raise HTTPException(
            429,
            "Too many attempts. Try again later.",
            headers={
                "Retry-After": str(state["locked_until"] - now),
                "Cache-Control": "no-store",
            },
        )


def is_totp(code: str) -> bool:
    code = code.strip()
    return len(code) == 6 and code.isascii() and code.isdecimal()


async def reject_code(
    db: AsyncSession, user: User, state: dict, now: int, *, totp: bool = False
) -> None:
    count = state.get("failures", 0) + 1
    state["failures"] = count if count < 5 else 0
    if count >= 5:
        state["locked_until"] = now + 900
    if totp:
        state["totp_failures"] = min(
            state.get("totp_failures", 0) + 1, TOTP_FAILURE_CEILING
        )
    user.authenticator = state
    await db.commit()
    check_lock(state, now)
    raise HTTPException(400, "Invalid or already used code")


def decrypt_secret(value: str, settings: Settings) -> str:
    try:
        return cipher(settings).decrypt(value.encode()).decode()
    except InvalidToken as exc:
        raise HTTPException(503, "Authenticator service is unavailable") from exc


def consume_factor(state: dict, code: str, settings: Settings, now: int) -> bool:
    # Require working encryption keys even when a recovery code is used.
    secret = decrypt_secret(state["secret"], settings)
    step = None
    if state.get("totp_failures", 0) < TOTP_FAILURE_CEILING:
        step = matching_step(secret, code.strip(), state.get("last_step", -1), now)
    elif is_totp(code):
        raise HTTPException(400, "Use an authenticator recovery code to continue.")
    if step is not None:
        state["secret"] = cipher(settings).rotate(state["secret"].encode()).decode()
        state["last_step"] = step
        return True
    hashed = digest(code.replace("-", "").strip().upper())
    recovery = state.get("recovery", [])
    for entry in recovery:
        if hmac.compare_digest(entry, hashed):
            state["secret"] = cipher(settings).rotate(state["secret"].encode()).decode()
            state["recovery"] = [item for item in recovery if item != entry]
            return True
    return False


async def verify_challenge(
    db: AsyncSession,
    ticket: str,
    code: str,
    settings: Settings,
    *,
    request: Request | None = None,
) -> User:
    try:
        identifier, nonce = ticket.split(".", 1)
        user_id = uuid.UUID(identifier)
    except ValueError as exc:
        raise HTTPException(401, "Sign-in challenge expired. Start again.") from exc
    user = await lock_user(db, user_id)
    state = dict(user.authenticator or {})
    now = int(time.time())
    if (
        not enabled(user)
        or state.get("challenge_until", 0) <= now
        or not hmac.compare_digest(state.get("challenge", ""), digest(nonce))
        or not hmac.compare_digest(
            state.get("challenge_stamp", ""), credential_stamp(user)
        )
    ):
        raise HTTPException(401, "Sign-in challenge expired. Start again.")
    if request is not None:
        request.state.audit_actor_id = user.id
    await admit_identity(request, "mfa_actor", str(user.id))
    check_lock(state, now)
    codes_left = len(state.get("recovery", []))
    if not consume_factor(state, code, settings, now):
        await reject_code(db, user, state, now, totp=is_totp(code))
    if len(state.get("recovery", [])) < codes_left:
        await queue_account_notice(db, user, "RECOVERY_CODE_USED")
    for key in (
        "challenge",
        "challenge_until",
        "challenge_stamp",
        "failures",
        "locked_until",
        "totp_failures",
    ):
        state.pop(key, None)
    user.authenticator = state
    return user


async def prepare(db: AsyncSession, user: User, settings: Settings) -> dict[str, str]:
    if enabled(user):
        raise HTTPException(409, "An authenticator app is already enabled")
    state = dict(user.authenticator or {})
    now = int(time.time())
    check_lock(state, now)
    secret = base64.b32encode(secrets.token_bytes(20)).decode()
    state.update(
        pending=cipher(settings).encrypt(secret.encode()).decode(),
        pending_until=now + SETUP_SECONDS,
        pending_stamp=credential_stamp(user),
    )
    user.authenticator = state
    label = quote(f"VMIS:{user.email}", safe="")
    uri = f"otpauth://totp/{label}?{urlencode({'secret': secret, 'issuer': 'VMIS'})}"
    buffer = io.BytesIO()
    qrcode.make(uri).save(buffer, format="PNG")
    qr = base64.b64encode(buffer.getvalue()).decode()
    await capture(
        db,
        actor_user_id=user.id,
        action="MFA_SETUP_STARTED",
        entity_type="user",
        entity_id=user.id,
    )
    await db.commit()
    return {"secret": secret, "qr_png": qr}


async def confirm(
    db: AsyncSession, user: User, code: str, settings: Settings
) -> list[str]:
    state = dict(user.authenticator or {})
    now = int(time.time())
    if (
        enabled(user)
        or not state.get("pending")
        or state.get("pending_until", 0) <= now
        or not hmac.compare_digest(
            state.get("pending_stamp", ""), credential_stamp(user)
        )
    ):
        raise HTTPException(409, "Setup expired. Start again.")
    check_lock(state, now)
    secret = decrypt_secret(state["pending"], settings)
    step = matching_step(secret, code.strip(), -1, now)
    if step is None:
        await reject_code(db, user, state, now)
    raw = [secrets.token_hex(16).upper() for _ in range(10)]
    user.authenticator = {
        "secret": state["pending"],
        "last_step": step,
        "recovery": [digest(code) for code in raw],
    }
    await revoke_sessions(db, user, "AUTHENTICATOR_ENABLED")
    await queue_account_notice(db, user, "TWO_FACTOR_ON")
    return ["-".join(code[i : i + 4] for i in range(0, len(code), 4)) for code in raw]


async def disable(db: AsyncSession, user: User, code: str, settings: Settings) -> None:
    if not enabled(user):
        raise HTTPException(409, "Authenticator app is not enabled")
    state = dict(user.authenticator or {})
    now = int(time.time())
    check_lock(state, now)
    if not consume_factor(state, code, settings, now):
        await reject_code(db, user, state, now, totp=is_totp(code))
    user.authenticator = None
    await revoke_sessions(db, user, "AUTHENTICATOR_DISABLED")
    await queue_account_notice(db, user, "TWO_FACTOR_OFF")


async def revoke_sessions(db: AsyncSession, user: User, action: str) -> None:
    user.auth_version = (user.auth_version or 0) + 1
    await db.execute(
        update(AuthSession)
        .where(AuthSession.user_id == user.id, AuthSession.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC))
    )
    await emit(
        db,
        WorkflowActor(user.id, frozenset(), frozenset(), True),
        "user",
        user.id,
        action,
        data={"sessions_revoked": True},
        recorder=capture,
    )
