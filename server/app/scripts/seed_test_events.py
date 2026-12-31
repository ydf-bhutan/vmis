"""Create events at each stage for testing and user acceptance testing.

Testing attendance, completion, finalizing and certificates normally means
waiting for an event to run. This command creates published events that are
starting soon, in progress and already ended, and registers existing
volunteers, so every stage can be tried at once. Each run adds a new set whose
titles start with "[Test]".

It refuses to run when APP_ENV is production: real records must come from real
events. Run it from server/:

    uv run python -m app.scripts.seed_test_events --apply
"""

import argparse
import asyncio
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import get_settings
from app.db.models import register_models
from app.modules.event_types.models.event_type import EventType
from app.modules.events.models.event import Event
from app.modules.events.models.registration import EventRegistration
from app.modules.events.models.session import EventSession
from app.modules.roles.models import Role, UserRole
from app.modules.users.models import User, UserStatus

ZONE = ZoneInfo("Asia/Thimphu")


@dataclass(frozen=True)
class Stage:
    title: str
    description: str
    starts_in: timedelta
    duration: timedelta
    registration_open: bool
    register_volunteers: bool
    review_first: bool = False


STAGES = (
    Stage(
        "[Test] Starting in one hour",
        "Registration is open. Register, join the waitlist or close registration early.",
        timedelta(hours=1),
        timedelta(hours=2),
        registration_open=True,
        register_volunteers=False,
    ),
    Stage(
        "[Test] In progress",
        "Started an hour ago. Check volunteers in with the attendance QR codes.",
        timedelta(hours=-1),
        timedelta(hours=3),
        registration_open=False,
        register_volunteers=True,
    ),
    Stage(
        "[Test] Ended, attendance to mark",
        "Ended an hour ago. Mark attendance, then submit the event report.",
        timedelta(hours=-4),
        timedelta(hours=3),
        registration_open=False,
        register_volunteers=True,
    ),
    Stage(
        "[Test] Ended, attendance needs review",
        "One volunteer checked in without checking out, so their attendance needs review.",
        timedelta(hours=-5),
        timedelta(hours=3),
        registration_open=False,
        register_volunteers=True,
        review_first=True,
    ),
)


def _feedback_questions(event_id: uuid.UUID) -> list[dict]:
    return [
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
    ]


async def _owner(db: AsyncSession, email: str | None) -> uuid.UUID:
    query = select(User.id).where(
        User.status == UserStatus.ACTIVE, User.deleted_at.is_(None)
    )
    if email:
        query = query.where(func.lower(User.email) == email.casefold())
    else:
        query = (
            query.join(UserRole, UserRole.user_id == User.id)
            .join(Role, Role.id == UserRole.role_id)
            .where(Role.code == "ADMIN", Role.is_active.is_(True))
            .order_by(User.created_at)
        )
    owner = await db.scalar(query.limit(1))
    if owner is None:
        raise SystemExit(
            "No active account found to own the test events."
            if email
            else "No active administrator found. Pass --owner-email."
        )
    return owner


async def _volunteers(db: AsyncSession, limit: int) -> list[uuid.UUID]:
    return list(
        await db.scalars(
            select(User.id)
            .join(UserRole, UserRole.user_id == User.id)
            .join(Role, Role.id == UserRole.role_id)
            .where(
                Role.code == "VOLUNTEER",
                User.status == UserStatus.ACTIVE,
                User.deleted_at.is_(None),
                User.email_verified_at.is_not(None),
                User.volunteer_enrolled_at.is_not(None),
            )
            .order_by(User.created_at, User.id)
            .limit(limit)
        )
    )


async def seed(
    db: AsyncSession, *, owner_email: str | None = None, volunteer_limit: int = 5
) -> tuple[int, int]:
    """Create one event per stage; returns (events, registrations)."""
    event_type = await db.scalar(
        select(EventType)
        .where(EventType.is_active.is_(True))
        .order_by(EventType.name)
        .limit(1)
    )
    if event_type is None:
        raise SystemExit("Add an active event type before creating test events.")
    owner = await _owner(db, owner_email)
    volunteers = await _volunteers(db, volunteer_limit)
    now = datetime.now(UTC).replace(second=0, microsecond=0)
    registrations = 0
    for stage in STAGES:
        start = now + stage.starts_in
        end = start + stage.duration
        event_id = uuid.uuid4()
        db.add(
            Event(
                id=event_id,
                title=stage.title,
                description=f"<p>{stage.description}</p>",
                event_type_id=event_type.id,
                created_by_user_id=owner,
                timezone_name="Asia/Thimphu",
                start_at=start,
                end_at=end,
                registration_closes_at=(
                    start - timedelta(minutes=10)
                    if stage.registration_open
                    else start - timedelta(hours=1)
                ),
                service_hours=Decimal(2),
                capacity=50,
                status="OPEN",
                approval_status="NOT_SUBMITTED",
                published_at=start - timedelta(days=1),
                venue_name="<p>Test venue, Thimphu</p>",
                feedback_questions=_feedback_questions(event_id),
            )
        )
        await db.flush()
        if start.astimezone(ZONE).date() == end.astimezone(ZONE).date():
            db.add(
                EventSession(
                    event_id=event_id,
                    session_order=0,
                    session_date=start.astimezone(ZONE).date(),
                    start_at=start,
                    end_at=end,
                    service_hours=Decimal(2),
                )
            )
        if not stage.register_volunteers:
            continue
        for index, volunteer in enumerate(volunteers):
            review = stage.review_first and index == 0
            db.add(
                EventRegistration(
                    event_id=event_id,
                    volunteer_user_id=volunteer,
                    status="REGISTERED",
                    registered_at=start - timedelta(hours=2),
                    check_in_at=start if review else None,
                    attendance_review_required=review,
                )
            )
            registrations += 1
    await db.commit()
    return len(STAGES), registrations


async def main_async(owner_email: str | None, volunteer_limit: int) -> None:
    settings = get_settings()
    if settings.app_env == "production":
        raise SystemExit("Test events cannot be created in production.")
    register_models()
    engine = create_async_engine(settings.database_url, poolclass=NullPool)
    try:
        async with AsyncSession(engine, expire_on_commit=False) as db:
            events, registrations = await seed(
                db, owner_email=owner_email, volunteer_limit=volunteer_limit
            )
    finally:
        await engine.dispose()
    print(f"Created {events} test events with {registrations} registrations.")
    if registrations == 0:
        print(
            "No enrolled volunteers were found, so nobody is registered. "
            "Finish volunteer setup for a test account and run this again."
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--apply", action="store_true", required=True)
    parser.add_argument(
        "--owner-email", help="Account that owns the events (default: an admin)."
    )
    parser.add_argument(
        "--volunteers",
        type=int,
        default=5,
        choices=range(51),
        metavar="0-50",
        help="How many enrolled volunteers to register (default: 5).",
    )
    args = parser.parse_args()
    asyncio.run(main_async(args.owner_email, args.volunteers))


if __name__ == "__main__":
    main()
