import logging
from datetime import timedelta

from fastapi import HTTPException, Request
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.rate_limit import admit_identity, delay_recovery_response
from app.modules.auth.services.account_links import queue_account_link
from app.modules.emails.services.settings import effective_email_settings
from app.modules.onboarding.services.audit_capture import record
from app.modules.users.models import UserStatus
from app.modules.users.repositories.users import get_user_by_email_for_update

logger = logging.getLogger(__name__)

UNAVAILABLE = "Password recovery is temporarily unavailable. Contact your VMIS administrator for help."


async def request_password_recovery(
    session: AsyncSession, settings: Settings, email: str, request: Request
) -> None:
    if (
        settings.turnstile_secret_key is None
        or not (await effective_email_settings(session, settings)).email_enabled
    ):
        raise HTTPException(503, UNAVAILABLE)

    email = email.lower()
    allowed = await admit_identity(request, "recovery_recipient", email, silent=True)
    if allowed:
        try:
            user = await get_user_by_email_for_update(session, email)
            if user and user.status == UserStatus.ACTIVE and user.email_verified_at:
                # Leave existing links usable until expiry or a successful password reset.
                await queue_account_link(
                    session, user, "RECOVERY", settings, timedelta(minutes=30)
                )
                await record(
                    session,
                    actor_user_id=None,
                    action="PASSWORD_RECOVERY_QUEUED",
                    entity_type="user",
                    entity_id=user.id,
                )
            await session.commit()
        except SQLAlchemyError:
            await session.rollback()
            # Keep the public response independent of whether an account matched.
            logger.error("Unable to queue password recovery email")

    # Reduce timing differences between queued, unmatched and throttled requests.
    await delay_recovery_response(request)
