import uuid

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.events.models import Event
from app.modules.notifications.schemas.notification import NotificationSend
from app.modules.notifications.services.notifications import NotificationService
from app.modules.permissions.repositories import permission_users
from app.modules.service_hours.models import CoordinatorServiceContribution
from app.modules.users.models import User, UserStatus

Contribution = CoordinatorServiceContribution


async def tell_contributor(
    db: AsyncSession, event: Event, record: Contribution, actor_id: uuid.UUID
) -> None:
    if record.user_id == actor_id:
        return
    manages = record.manages_event
    await NotificationService(db).send(
        NotificationSend(
            type="EVENT_TEAM_ADDED",
            category="EVENT",
            title="You were added to an event team",
            body=f'You can now help manage "{event.title}".'
            if manages
            else f'You were added as a contributor to "{event.title}". After it ends, you can submit your hours.',
            recipient_ids=[record.user_id],
            channels=["IN_APP"],
            # Contributors who do not manage the event cannot open its page.
            action_path=f"/dashboard/events/{event.id}"
            if manages
            else "/dashboard/volunteer-progress",
            idempotency_key=f"event-team:{record.id}:{record.version}",
        )
    )


async def tell_removed_manager(
    db: AsyncSession, event: Event, record: Contribution, actor_id: uuid.UUID
) -> None:
    if record.user_id == actor_id:
        return
    await NotificationService(db).send(
        NotificationSend(
            type="EVENT_TEAM_REMOVED",
            category="EVENT",
            title="You no longer manage an event",
            body=f'You can no longer manage "{event.title}". You can still submit hours for the work you did.',
            recipient_ids=[record.user_id],
            channels=["IN_APP"],
            action_path="/dashboard/volunteer-progress",
            idempotency_key=f"event-team:{record.id}:{record.version}",
        )
    )


async def tell_hours_reviewers(
    db: AsyncSession, event: Event, record: Contribution
) -> None:
    """The people running the event, or admins when none of them can verify hours."""
    can_verify = permission_users("hours.verify")
    team = select(Contribution.user_id).where(
        Contribution.event_id == event.id, Contribution.manages_event.is_(True)
    )
    reviewers = select(User.id).where(
        User.status == UserStatus.ACTIVE,
        User.deleted_at.is_(None),
        User.id != record.user_id,
        User.id.in_(can_verify),
    )
    people = list(
        await db.scalars(
            reviewers.where(
                or_(User.id == event.created_by_user_id, User.id.in_(team))
            ).limit(500)
        )
    ) or list(
        await db.scalars(
            reviewers.where(User.id.in_(permission_users("events.manage_all"))).limit(
                500
            )
        )
    )
    if not people:
        return
    await NotificationService(db).send(
        NotificationSend(
            type="CONTRIBUTION_SUBMITTED",
            category="EVENT",
            title="Coordinator hours to review",
            body=f'A coordinator submitted their hours for "{event.title}". Open the event to review them.',
            recipient_ids=people,
            channels=["IN_APP"],
            action_path=f"/dashboard/events/{event.id}",
            idempotency_key=f"contribution:{record.id}:{record.version}",
        )
    )


HOURS_DECISIONS = {
    "VERIFIED": ("Your hours were verified", "were verified."),
    "CHANGES_REQUESTED": (
        "Changes requested on your hours",
        "need changes. Read the feedback, then submit them again.",
    ),
    "REJECTED": (
        "Your hours were not accepted",
        "were not accepted. Open VMIS to read the feedback.",
    ),
}


async def tell_hours_decision(
    db: AsyncSession, event: Event, record: Contribution
) -> None:
    title, outcome = HOURS_DECISIONS[record.status]
    await NotificationService(db).send(
        NotificationSend(
            type=f"CONTRIBUTION_{record.status}",
            category="EVENT",
            title=title,
            body=f'Your hours for "{event.title}" {outcome}',
            recipient_ids=[record.user_id],
            # Good news needs no action, so it does not use an email.
            channels=["IN_APP"] if record.status == "VERIFIED" else ["IN_APP", "EMAIL"],
            action_path="/dashboard/volunteer-progress",
            idempotency_key=f"contribution:{record.id}:{record.version}",
        )
    )
