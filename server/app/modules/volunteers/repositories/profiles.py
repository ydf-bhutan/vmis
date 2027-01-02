import uuid

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.users.models import UserProfile


async def profile_with_programme(
    db: AsyncSession, user_id: uuid.UUID
) -> UserProfile | None:
    return await db.get(
        UserProfile,
        user_id,
        options=[
            selectinload(UserProfile.qualification_record),
            selectinload(UserProfile.profile_skill_records),
        ],
        populate_existing=True,
    )
