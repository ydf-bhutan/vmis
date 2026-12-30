from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth.models import AuthSession


async def get_refresh_session_for_update(
    session: AsyncSession, token_hash: str
) -> AuthSession | None:
    """Find a session by its current token or the one it replaced last."""
    return await session.scalar(
        select(AuthSession)
        .where(
            or_(
                AuthSession.token_hash == token_hash,
                AuthSession.previous_token_hash == token_hash,
            )
        )
        .with_for_update()
    )
