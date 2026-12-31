import uuid
from datetime import UTC, datetime, timedelta
from typing import Literal

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.modules.auth.models import AccountActionToken
from app.modules.auth.services.account_link_tokens import token_for
from app.modules.auth.services.security import hash_refresh_token
from app.modules.emails.schemas.job import EmailEnqueue
from app.modules.emails.services import EmailService
from app.modules.users.models import User


async def queue_account_link(
    session: AsyncSession,
    user: User,
    purpose: Literal["INVITATION", "RECOVERY"],
    settings: Settings,
    lifetime: timedelta,
) -> None:
    token_id = uuid.uuid4()
    session.add(
        AccountActionToken(
            id=token_id,
            user_id=user.id,
            token_hash=hash_refresh_token(token_for(token_id, settings)),
            purpose=purpose,
            expires_at=datetime.now(UTC) + lifetime,
        )
    )
    await session.flush()
    await EmailService(session).enqueue(
        EmailEnqueue(
            recipient_email=user.email,
            recipient_user_id=user.id,
            template_name="ACCOUNT_ACTION",
            context={"token_id": str(token_id)},
            idempotency_key=f"account-action:{token_id}",
        )
    )
