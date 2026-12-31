import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.events.models import EventFeedback


async def feedback_questions_locked(db: AsyncSession, event_id: uuid.UUID) -> bool:
    return bool(
        await db.scalar(
            select(func.count(EventFeedback.id)).where(
                EventFeedback.event_id == event_id
            )
        )
    )
