import hashlib
import hmac
import uuid
from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.modules.onboarding.models import EmailVerification, WorkflowEvent
from app.modules.onboarding.schemas import (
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
from app.modules.users.models import User


def token_for(identifier: uuid.UUID, settings: Settings) -> str:
    # Delivery workers can derive it from the outbox ID; raw tokens never enter SQL/logs.
    return hmac.new(
        settings.jwt_secret_key.encode(),
        f"vmis-email-verification:{identifier}".encode(),
        hashlib.sha256,
    ).hexdigest()


async def request(
    db: AsyncSession, actor: WorkflowActor, settings: Settings
) -> EmailVerificationResponse:
    async with mutation(db):
        await lock_users(db, actor.user_id)
        user = found(await db.get(User, actor.user_id), "User")
        if user.email_verified_at:
            return EmailVerificationResponse(
                email_verified=True, delivery_status="NOT_REQUIRED"
            )
        recent = await db.scalar(
            select(EmailVerification.id)
            .where(
                EmailVerification.user_id == actor.user_id,
                EmailVerification.created_at > now() - timedelta(seconds=60),
            )
            .limit(1)
        )
        if recent:
            raise HTTPException(
                429, "Wait before requesting another verification message"
            )
        await db.execute(
            update(EmailVerification)
            .where(
                EmailVerification.user_id == actor.user_id,
                EmailVerification.consumed_at.is_(None),
            )
            .values(consumed_at=now())
        )
        identifier = uuid.uuid4()
        token = token_for(identifier, settings)
        challenge = EmailVerification(
            id=identifier,
            user_id=user.id,
            email=user.email,
            token_hash=hashlib.sha256(token.encode()).hexdigest(),
            expires_at=now()
            + timedelta(seconds=settings.email_verification_ttl_seconds),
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
            development_token=token
            if settings.email_verification_debug_tokens
            else None,
        )
    return result


async def confirm(
    db: AsyncSession, actor: WorkflowActor, data: EmailVerificationConfirm
) -> EmailVerificationResponse:
    async with mutation(db):
        await lock_users(db, actor.user_id)
        row = await db.scalar(
            select(EmailVerification)
            .where(EmailVerification.id == data.verification_id)
            .with_for_update()
        )
        user = found(await db.get(User, actor.user_id), "User")
        if (
            row is None
            or row.user_id != actor.user_id
            or row.email != user.email
            or row.consumed_at is not None
            or row.expires_at <= now()
            or not hmac.compare_digest(
                row.token_hash, hashlib.sha256(data.token.encode()).hexdigest()
            )
        ):
            raise HTTPException(
                400, "Verification token is invalid, expired or already used"
            )
        row.consumed_at = user.email_verified_at = now()
        await emit(db, actor, "user", user.id, "EMAIL_VERIFIED", recipient=user.id)
    return EmailVerificationResponse(email_verified=True, delivery_status="VERIFIED")
