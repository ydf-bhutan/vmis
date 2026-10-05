import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.users.models import User


async def find_duplicate(
    session: AsyncSession, email: str, username: str
) -> User | None:
    return await session.scalar(
        select(User).where(
            or_(func.lower(User.email) == email, func.lower(User.username) == username)
        )
    )


async def get_user_by_email_for_update(
    session: AsyncSession, email: str
) -> User | None:
    return await session.scalar(
        select(User).where(User.email == email).with_for_update()
    )


async def get_user_by_id(session: AsyncSession, user_id: uuid.UUID) -> User | None:
    return await session.get(User, user_id)
