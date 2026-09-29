from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth.models import AuthSession


async def get_refresh_session_for_update(
    session: AsyncSession, token_hash: str
) -> AuthSession | None:
    return await session.scalar(
        select(AuthSession)
        .where(AuthSession.token_hash == token_hash)
        .with_for_update()
    )
