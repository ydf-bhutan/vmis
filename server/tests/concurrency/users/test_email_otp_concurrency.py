"""Independent transactions serialize resend, guesses and single-use confirmation."""

import asyncio
import os
import uuid

import pytest
from fastapi import HTTPException
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.core.config import get_settings
from app.db.models import register_models
from app.modules.audit.models import AuditOutbox
from app.modules.auth.models import AuthSession
from app.modules.onboarding.models import EmailVerification, WorkflowEvent
from app.modules.onboarding.schemas.status import EmailVerificationConfirm
from app.modules.onboarding.services.common import WorkflowActor
from app.modules.onboarding.services.email_verification import (
    confirm,
    request,
    token_for,
)
from app.modules.users.models import User, UserStatus
from tests.support.environment import validate_test_database_url

TARGET = os.environ.get("TEST_DATABASE_URL")
pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.skipif(not TARGET, reason="Requires disposable PostgreSQL"),
]


@pytest.mark.parametrize("correct", [True, False])
async def test_resends_and_otp_confirmation_serialize_at_the_user_boundary(correct):
    assert TARGET
    register_models()
    engine = create_async_engine(validate_test_database_url(TARGET))
    identifier = uuid.uuid4()
    settings = get_settings()
    actor = WorkflowActor(identifier, frozenset(), frozenset(), False)
    try:
        async with AsyncSession(engine) as db:
            db.add(
                User(
                    id=identifier,
                    email=f"otp-race-{identifier.hex}@example.com",
                    username=identifier.hex,
                    password_hash="unused",
                    status=UserStatus.ACTIVE,
                )
            )
            await db.commit()

        async def resend():
            async with AsyncSession(engine, expire_on_commit=False) as db:
                try:
                    return await request(db, actor, settings)
                except HTTPException as error:
                    return error.status_code

        responses = await asyncio.wait_for(
            asyncio.gather(resend(), resend()), timeout=20
        )
        assert sum(response == 429 for response in responses) == 1
        challenge = next(response for response in responses if response != 429)
        code = token_for(challenge.verification_id, settings)
        if not correct:
            code = "000000" if code != "000000" else "000001"
        payload = EmailVerificationConfirm(
            verification_id=challenge.verification_id, code=code
        )

        async def submit():
            async with AsyncSession(engine, expire_on_commit=False) as db:
                try:
                    await confirm(db, actor, payload, settings)
                    return 200
                except HTTPException as error:
                    return error.status_code

        results = await asyncio.wait_for(
            asyncio.gather(*(submit() for _ in range(2 if correct else 5))), timeout=20
        )
        assert sorted(results) == ([200, 400] if correct else [400, 400, 400, 400, 429])
        async with AsyncSession(engine) as db:
            record = await db.get(EmailVerification, challenge.verification_id)
            user = await db.get(User, identifier)
            assert record.consumed_at is not None
            assert record.failed_attempts == (0 if correct else 5)
            assert bool(user.email_verified_at) is correct
            assert user.auth_version == (1 if correct else 0)
            assert await db.scalar(
                select(func.count())
                .select_from(AuditOutbox)
                .where(
                    AuditOutbox.payload["entity_id"].astext == str(identifier),
                    AuditOutbox.payload["action"].astext == "EMAIL_VERIFIED",
                )
            ) == (1 if correct else 0)
    finally:
        async with AsyncSession(engine) as db:
            await db.execute(
                delete(WorkflowEvent).where(
                    WorkflowEvent.recipient_user_id == identifier
                )
            )
            await db.execute(
                delete(AuditOutbox).where(
                    AuditOutbox.payload["entity_id"].astext == str(identifier)
                )
            )
            await db.execute(
                delete(EmailVerification).where(EmailVerification.user_id == identifier)
            )
            await db.execute(
                delete(AuthSession).where(AuthSession.user_id == identifier)
            )
            await db.execute(delete(User).where(User.id == identifier))
            await db.commit()
        await engine.dispose()
