"""Security emails about an account. They never carry a password, code or link."""

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.emails.schemas import AccountNotice, EmailEnqueue
from app.modules.emails.services import EmailService
from app.modules.onboarding.services.common import now
from app.modules.users.models import User


async def queue_account_notice(
    db: AsyncSession, user: User, notice: AccountNotice, *, email: str | None = None
) -> None:
    """Queue in the caller's transaction. Preferences do not apply to these.

    `email` is only for telling the previous address that it was replaced.
    """
    await EmailService(db).enqueue(
        EmailEnqueue(
            recipient_email=email or user.email,
            recipient_user_id=user.id,
            template_name="ACCOUNT_NOTICE",
            context={"notice": notice, "occurred_at": now()},
            idempotency_key=f"account-notice:{uuid.uuid4()}",
        )
    )
