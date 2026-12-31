import hashlib
import hmac
import uuid
from datetime import timedelta

from fastapi import HTTPException, Request
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.modules.audit.services.capture import capture
from app.modules.auth.models import AuthSession
from app.modules.auth.services.auth import create_login_session
from app.modules.auth.services.mfa import enabled
from app.modules.onboarding.models import EmailVerification, WorkflowEvent
from app.modules.onboarding.schemas.status import (
    EmailVerificationConfirm,
    EmailVerificationResponse,
)
from app.modules.onboarding.services.common import (
    WorkflowActor,
    emit,
    found,
    lock_users,
    mutation,
    now,
)
from app.modules.users.models import User, UserStatus

MAX_ATTEMPTS = 5
RESEND_SECONDS = 60
MAX_REQUESTS_PER_HOUR = 5


def token_for(identifier: uuid.UUID, settings: Settings) -> str:
    # A random 128-bit challenge ID and a purpose-separated server key let the
    # delivery worker reproduce a code without storing plaintext in SQL/outbox.
    digest = hmac.new(
        settings.jwt_secret_key.encode(),
        f"vmis-email-otp-generation:v1:{identifier}".encode(),
        hashlib.sha256,
    ).digest()
    return f"{int.from_bytes(digest, 'big') % 1_000_000:06d}"


def hash_code(identifier: uuid.UUID, code: str, settings: Settings) -> str:
    # A bare digest of a six-digit code is cheap to enumerate after a DB leak.
    return hmac.new(
        settings.jwt_secret_key.encode(),
        f"vmis-email-otp-storage:v1:{identifier}:{code}".encode(),
        hashlib.sha256,
    ).hexdigest()


async def request(
    db: AsyncSession, actor: WorkflowActor, settings: Settings
) -> EmailVerificationResponse:
    return await _issue(db, actor.user_id, settings)


async def first_challenge(
    db: AsyncSession, user: User, settings: Settings
) -> EmailVerificationResponse | None:
    """The code for a new verification session: a live one, or a newly sent one.

    The session request has already proved the password and passed its own
    Turnstile check, so the first code needs no second check. The usual
    cooldown and hourly cap still apply; when they block a new code, the
    latest one is returned instead so the reader can still type it.
    """
    if user.email_verified_at is not None:
        return None
    live = await db.scalar(
        select(EmailVerification)
        .where(
            EmailVerification.user_id == user.id,
            EmailVerification.email == user.email,
            EmailVerification.consumed_at.is_(None),
            EmailVerification.expires_at > now(),
        )
        .order_by(EmailVerification.created_at.desc(), EmailVerification.id.desc())
        .limit(1)
    )
    if live is not None:
        return EmailVerificationResponse(
            verification_id=live.id,
            expires_at=live.expires_at,
            resend_available_at=live.created_at + timedelta(seconds=RESEND_SECONDS),
        )
    try:
        return await _issue(db, user.id, settings)
    except HTTPException as error:
        if error.status_code != 429:
            raise
        return await current_challenge(db, user)


async def _issue(
    db: AsyncSession, user_id: uuid.UUID, settings: Settings
) -> EmailVerificationResponse:
    async with mutation(db):
        await lock_users(db, user_id)
        user = found(await db.get(User, user_id, populate_existing=True), "User")
        if user.deleted_at is not None or user.status != UserStatus.ACTIVE:
            raise HTTPException(401, "Account is unavailable")
        if user.email_verified_at:
            return EmailVerificationResponse(
                email_verified=True, delivery_status="NOT_REQUIRED"
            )
        count = await db.scalar(
            select(func.count())
            .select_from(EmailVerification)
            .where(
                EmailVerification.user_id == user_id,
                EmailVerification.created_at > now() - timedelta(hours=1),
            )
        )
        if count and count >= MAX_REQUESTS_PER_HOUR:
            raise HTTPException(
                429,
                "Too many verification requests. Try again in an hour.",
                headers={"Retry-After": "3600"},
            )
        recent = await db.scalar(
            select(EmailVerification.id)
            .where(
                EmailVerification.user_id == user_id,
                EmailVerification.created_at
                > now() - timedelta(seconds=RESEND_SECONDS),
            )
            .limit(1)
        )
        if recent:
            raise HTTPException(
                429,
                "Wait before requesting another verification message",
                headers={"Retry-After": str(RESEND_SECONDS)},
            )
        await db.execute(
            update(EmailVerification)
            .where(
                EmailVerification.user_id == user_id,
                EmailVerification.consumed_at.is_(None),
            )
            .values(consumed_at=now())
        )
        identifier = uuid.uuid4()
        token = token_for(identifier, settings)
        from app.modules.emails.services.settings import effective_email_settings

        email_settings = await effective_email_settings(db, settings)
        challenge = EmailVerification(
            id=identifier,
            user_id=user.id,
            email=user.email,
            token_hash=hash_code(identifier, token, settings),
            expires_at=now()
            + timedelta(
                seconds=min(email_settings.email_verification_ttl_seconds, 600)
            ),
        )
        db.add(challenge)
        db.add(
            WorkflowEvent(
                topic="email.VERIFICATION_REQUESTED",
                recipient_user_id=user.id,
                payload={"verification_id": str(identifier), "user_id": str(user.id)},
            )
        )
        await db.flush()
        result = EmailVerificationResponse(
            verification_id=identifier,
            expires_at=challenge.expires_at,
            resend_available_at=now() + timedelta(seconds=RESEND_SECONDS),
        )
    return result


async def confirm(
    db: AsyncSession,
    actor: WorkflowActor,
    data: EmailVerificationConfirm,
    settings: Settings,
) -> EmailVerificationResponse:
    result, _ = await _confirm(db, actor, data, settings)
    return result


async def confirm_and_login(
    db: AsyncSession,
    actor: WorkflowActor,
    data: EmailVerificationConfirm,
    settings: Settings,
    request: Request,
) -> tuple[EmailVerificationResponse, tuple[str, str] | None]:
    return await _confirm(db, actor, data, settings, request)


async def _confirm(
    db: AsyncSession,
    actor: WorkflowActor,
    data: EmailVerificationConfirm,
    settings: Settings,
    request: Request | None = None,
) -> tuple[EmailVerificationResponse, tuple[str, str] | None]:
    failure = None
    tokens = None
    async with mutation(db):
        await lock_users(db, actor.user_id)
        row = await db.scalar(
            select(EmailVerification)
            .where(EmailVerification.id == data.verification_id)
            .with_for_update()
        )
        user = found(await db.get(User, actor.user_id, populate_existing=True), "User")
        if (
            row is None
            or row.user_id != actor.user_id
            or row.email != user.email
            or row.consumed_at is not None
            or row.expires_at <= now()
            or row.failed_attempts >= MAX_ATTEMPTS
            or user.deleted_at is not None
            or user.status != UserStatus.ACTIVE
        ):
            failure = HTTPException(
                400, "Verification code is invalid, expired or already used"
            )
        elif not hmac.compare_digest(
            row.token_hash, hash_code(row.id, data.code, settings)
        ):
            row.failed_attempts += 1
            if row.failed_attempts >= MAX_ATTEMPTS:
                row.consumed_at = now()
                failure = HTTPException(
                    429, "Too many incorrect codes. Request a new code."
                )
            else:
                failure = HTTPException(
                    400,
                    "Incorrect verification code. Check the latest email and try again.",
                )
        else:
            row.consumed_at = user.email_verified_at = now()
            user.auth_version = (user.auth_version or 0) + 1
            await db.execute(
                update(AuthSession)
                .where(AuthSession.user_id == user.id, AuthSession.revoked_at.is_(None))
                .values(revoked_at=now())
            )
            await emit(
                db,
                actor,
                "user",
                user.id,
                "EMAIL_VERIFIED",
                recipient=user.id,
                recorder=capture,
            )
            if request is not None and not enabled(user):
                tokens = await create_login_session(db, user, request, settings)
    # Failed-attempt counters must commit before returning an error; raising
    # inside mutation() would roll them back and permit unlimited guesses.
    if failure:
        raise failure
    return EmailVerificationResponse(
        email_verified=True, delivery_status="VERIFIED"
    ), tokens


async def current_challenge(
    db: AsyncSession, user: User
) -> EmailVerificationResponse | None:
    row = await db.scalar(
        select(EmailVerification)
        .where(
            EmailVerification.user_id == user.id, EmailVerification.email == user.email
        )
        .order_by(EmailVerification.created_at.desc(), EmailVerification.id.desc())
        .limit(1)
    )
    if row is None:
        return None
    return EmailVerificationResponse(
        verification_id=row.id,
        expires_at=min(row.expires_at, now()) if row.consumed_at else row.expires_at,
        resend_available_at=row.created_at + timedelta(seconds=RESEND_SECONDS),
    )
