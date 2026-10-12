import uuid
from datetime import UTC, datetime

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth.models import AccountActionToken


async def invalidate_account_action_tokens(
    session: AsyncSession, user_id: uuid.UUID
) -> None:
    await session.execute(
        update(AccountActionToken)
        .where(
            AccountActionToken.user_id == user_id,
            AccountActionToken.used_at.is_(None),
        )
        .values(used_at=datetime.now(UTC))
    )


async def get_account_action_token_for_update(
    session: AsyncSession, token_hash: str
) -> AccountActionToken | None:
    return await session.scalar(
        select(AccountActionToken)
        .where(AccountActionToken.token_hash == token_hash)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
