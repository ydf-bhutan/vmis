import uuid
from typing import Literal

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.notifications.models import NotificationPreference, NotificationReceipt
from app.modules.notifications.schemas.notification import PreferenceUpdate
from app.modules.onboarding.services.common import mutation, now
from app.modules.users.models import User


async def save_preference(
    category: Literal["WORKFLOW", "EVENT", "RECOGNITION"],
    data: PreferenceUpdate,
    user: User,
    db: AsyncSession,
) -> None:
    async with mutation(db):
        await db.execute(
            insert(NotificationPreference)
            .values(
                id=uuid.uuid4(), user_id=user.id, category=category, **data.model_dump()
            )
            .on_conflict_do_update(
                constraint="uq_notification_preference",
                set_={**data.model_dump(), "updated_at": now()},
            )
        )


async def dismiss_notification(
    identifier: uuid.UUID,
    user: User,
    db: AsyncSession,
) -> None:
    async with mutation(db):
        row = await db.scalar(
            select(NotificationReceipt)
            .where(
                NotificationReceipt.id == identifier,
                NotificationReceipt.user_id == user.id,
                NotificationReceipt.in_app.is_(True),
            )
            .with_for_update()
        )
        if row is None:
            raise HTTPException(404, "Notification not found")
        row.dismissed_at = row.dismissed_at or now()
