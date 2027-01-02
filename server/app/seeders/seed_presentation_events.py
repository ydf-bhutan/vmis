"""Create presentation events for the current Bhutanese date."""

import uuid
from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.event_types.models.event_type import EventType
from app.modules.events.models.classification import EventSdg
from app.modules.events.models.event import Event
from app.modules.events.models.session import EventSession
from app.modules.sdgs.models.sdg import Sdg

ZONE = ZoneInfo("Asia/Thimphu")
EVENTS = [
    (
        "Community Connections",
        "Meet fellow volunteers and explore practical ways to support local communities through inclusive service.",
        time(12),
        11,
    ),
    (
        "Youth Digital Skills Lab",
        "Practice digital communication and teamwork while helping participants build confidence using everyday technology.",
        time(14),
        4,
    ),
    (
        "Greener Neighborhoods Workshop",
        "Plan a community cleanup and discuss simple actions that reduce waste and protect shared spaces.",
        time(14),
        13,
    ),
    (
        "Wellbeing and Peer Support Circle",
        "Exchange ideas for supporting volunteer wellbeing and creating welcoming spaces for young people.",
        time(14),
        3,
    ),
    (
        "Community Ideas Exchange",
        "Share ideas for future volunteer activities and learn how participants can turn community needs into action.",
        time(16),
        11,
    ),
    (
        "Youth Leadership Evening",
        "Explore leadership, teamwork and ways to coordinate inclusive youth-led initiatives.",
        time(23, 30),
        4,
    ),
]


async def seed(db: AsyncSession, admin_id: uuid.UUID) -> int:
    now = datetime.now(UTC)
    today = now.astimezone(ZONE).date()
    event_type = await db.scalar(
        select(EventType)
        .where(EventType.is_active.is_(True))
        .order_by(EventType.name)
        .limit(1)
    )
    if event_type is None:
        raise ValueError(
            "Seed an active event type before creating presentation events."
        )
    goals = {
        row.goal_number: row.id
        for row in (
            await db.scalars(select(Sdg).where(Sdg.goal_number.in_([3, 4, 11, 13])))
        ).all()
    }
    if len(goals) != 4:
        raise ValueError(
            "Seed the SDG reference catalog before creating presentation events."
        )
    created = 0
    async with db.begin_nested():
        for title, description, end_time, goal in EVENTS:
            event_id = uuid.uuid5(
                uuid.NAMESPACE_URL, f"vmis:presentation:{today.isoformat()}:{title}"
            )
            if await db.get(Event, event_id):
                continue
            end = datetime.combine(today, end_time, ZONE).astimezone(UTC)
            if end <= now:
                continue
            start = end - timedelta(hours=3)
            db.add(
                Event(
                    id=event_id,
                    title=f"[Demo] {title}",
                    description=f"<p>{description}</p>",
                    event_type_id=event_type.id,
                    created_by_user_id=admin_id,
                    start_at=start,
                    end_at=end,
                    registration_closes_at=end - timedelta(minutes=1),
                    service_hours=3,
                    capacity=100,
                    status="OPEN",
                    approval_status="APPROVED",
                    published_at=now,
                    venue_name="<p>Thimphu community venue</p>",
                    feedback_questions=[
                        {
                            "id": str(uuid.uuid5(event_id, "rating")),
                            "prompt": "How would you rate this activity?",
                            "response_type": "RATING",
                            "required": True,
                            "options": [],
                            "rating_max": 5,
                        },
                        {
                            "id": str(uuid.uuid5(event_id, "comment")),
                            "prompt": "What could we improve?",
                            "response_type": "LONG_TEXT",
                            "required": False,
                            "options": [],
                            "rating_max": 5,
                        },
                    ],
                )
            )
            await db.flush()
            db.add(
                EventSession(
                    event_id=event_id,
                    session_order=0,
                    session_date=today,
                    start_at=start,
                    end_at=end,
                    service_hours=3,
                )
            )
            db.add(EventSdg(event_id=event_id, sdg_id=goals[goal]))
            created += 1
    await db.commit()
    return created
