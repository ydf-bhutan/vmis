"""Participant event actions: register, join a waitlist, withdraw, save and unsave.

``prepare`` mirrors the checks a participant sees on the event page so Vimo only
offers actions that can succeed; ``execute`` relies on the event service, which
locks the event and re-validates capacity, audience and deadlines.
"""

from datetime import UTC, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.modules.assistant.actions.base import (
    ActionActor,
    ActionHandler,
    ActionOutcome,
    ActionPreview,
    ActionRejected,
)
from app.modules.assistant.tools.common import local_time
from app.modules.assistant.tools.projections import places
from app.modules.events.repositories import opportunities as event_repo
from app.modules.events.schemas.participation import EventVolunteerDetailRead
from app.modules.events.services import opportunities as opportunities_service
from app.modules.events.services import registrations as registrations_service


class EventArguments(BaseModel):
    model_config = ConfigDict(extra="forbid")
    event_id: UUID = Field(description="The event_id returned by an event lookup.")


class WithdrawalArguments(EventArguments):
    reason: str | None = Field(
        default=None,
        min_length=3,
        max_length=500,
        description="Optional reason the user gave for withdrawing.",
    )


def _event_link(event_id: UUID) -> str:
    return f"/dashboard/volunteer-events/{event_id}"


def _details(event: EventVolunteerDetailRead) -> list[tuple[str, str]]:
    rows = [("Event", event.title)]
    if starts := local_time(event.start_at, event.timezone_name):
        rows.append(("Starts", starts))
    if event.venue_name:
        rows.append(("Venue", event.venue_name))
    rows.append(("Places", places(event.capacity, event.registered_count)))
    return rows


async def _participant_view(
    db: AsyncSession, actor: ActionActor, event_id: UUID
) -> EventVolunteerDetailRead:
    event = await opportunities_service.volunteer_event_detail(
        db, event_id, actor.user_id
    )
    if event.current_user_on_event_team:
        raise ActionRejected(
            "You help run this event, so you can't take part as a participant."
        )
    return event


def _require_open_registration(event: EventVolunteerDetailRead) -> None:
    if not event.current_user_audience_matches:
        raise ActionRejected("This event isn't open to you.")
    closes = event.registration_closes_at
    if closes is not None and closes <= datetime.now(UTC):
        raise ActionRejected("Registration for this event has closed.")


class RegisterForEvent(ActionHandler[EventArguments]):
    kind = "event.register"
    tool_name = "request_event_registration"
    description = (
        "Offer to register the user for an event that has places left. The user "
        "must confirm before anything changes."
    )
    arguments = EventArguments
    permissions = frozenset({"registrations.create"})

    async def prepare(self, db, actor, arguments):
        event = await _participant_view(db, actor, arguments.event_id)
        if event.current_user_registration_status == "REGISTERED":
            raise ActionRejected("You're already registered for this event.")
        if event.current_user_registration_status == "WAITLISTED":
            raise ActionRejected("You're already on this event's waitlist.")
        _require_open_registration(event)
        if event.status == "FULL":
            raise ActionRejected(
                "This event is full. You can ask to join the waitlist instead."
            )
        if event.status != "OPEN":
            raise ActionRejected("This event isn't open for registration.")
        return ActionPreview(
            title=f"Register for {event.title}",
            summary="You'll be registered as a participant.",
            confirm_label="Register",
            details=_details(event),
        )

    async def execute(self, db, actor, arguments, settings: Settings):
        result = await registrations_service.register_for_event(
            db, arguments.event_id, actor.user_id, settings=settings
        )
        message = (
            "You're registered."
            if result.status == "REGISTERED"
            else "The event filled up, so you were added to the waitlist."
        )
        return ActionOutcome(message, _event_link(arguments.event_id), "Open event")


class JoinEventWaitlist(ActionHandler[EventArguments]):
    kind = "event.join_waitlist"
    tool_name = "request_event_waitlist"
    description = (
        "Offer to add the user to a full event's waitlist. The user must confirm "
        "before anything changes."
    )
    arguments = EventArguments
    permissions = frozenset({"registrations.create"})

    async def prepare(self, db, actor, arguments):
        event = await _participant_view(db, actor, arguments.event_id)
        if event.current_user_registration_status in {"REGISTERED", "WAITLISTED"}:
            raise ActionRejected("You're already signed up for this event.")
        _require_open_registration(event)
        if event.status == "OPEN":
            raise ActionRejected("This event still has places. You can register.")
        if event.status != "FULL":
            raise ActionRejected("This event isn't accepting a waitlist.")
        return ActionPreview(
            title=f"Join the waitlist for {event.title}",
            summary="You'll get a place automatically if one becomes available.",
            confirm_label="Join waitlist",
            details=_details(event),
        )

    async def execute(self, db, actor, arguments, settings: Settings):
        result = await registrations_service.register_for_event(
            db,
            arguments.event_id,
            actor.user_id,
            settings=settings,
            join_waitlist=True,
        )
        message = (
            "A place opened up, so you're registered."
            if result.status == "REGISTERED"
            else "You're on the waitlist."
        )
        return ActionOutcome(message, _event_link(arguments.event_id), "Open event")


class WithdrawFromEvent(ActionHandler[WithdrawalArguments]):
    kind = "event.withdraw"
    tool_name = "request_event_withdrawal"
    description = (
        "Offer to cancel the user's registration or waitlist place for an event. "
        "The user must confirm before anything changes."
    )
    arguments = WithdrawalArguments
    permissions = frozenset({"registrations.cancel"})

    async def prepare(self, db, actor, arguments):
        event = await _participant_view(db, actor, arguments.event_id)
        status = event.current_user_registration_status
        if status not in {"REGISTERED", "WAITLISTED"}:
            raise ActionRejected("You aren't signed up for this event.")
        details = _details(event)
        if arguments.reason:
            details.append(("Reason", arguments.reason))
        return ActionPreview(
            title=f"Withdraw from {event.title}",
            summary=(
                "Your registration will be cancelled."
                if status == "REGISTERED"
                else "You'll leave the waitlist."
            ),
            confirm_label="Withdraw",
            details=details,
        )

    async def execute(self, db, actor, arguments, settings: Settings):
        await registrations_service.cancel_my_registration(
            db, arguments.event_id, actor.user_id, arguments.reason, settings=settings
        )
        return ActionOutcome(
            "You've withdrawn from this event.",
            _event_link(arguments.event_id),
            "Open event",
        )


class SaveEvent(ActionHandler[EventArguments]):
    kind = "event.save"
    tool_name = "request_save_event"
    description = "Offer to save an upcoming event to the user's saved events."
    arguments = EventArguments
    permissions = frozenset({"activities.read"})
    audited = False

    async def prepare(self, db, actor, arguments):
        event = await opportunities_service.volunteer_event_detail(
            db, arguments.event_id, actor.user_id
        )
        if await event_repo.get_saved_event(db, arguments.event_id, actor.user_id):
            raise ActionRejected("This event is already in your saved events.")
        return ActionPreview(
            title=f"Save {event.title}",
            summary="It will appear in your saved events.",
            confirm_label="Save event",
            details=_details(event),
        )

    async def execute(self, db, actor, arguments, settings: Settings):
        await opportunities_service.save_volunteer_event(
            db, arguments.event_id, actor.user_id
        )
        return ActionOutcome(
            "Saved to your events.", "/dashboard/volunteer-events", "Browse events"
        )


class UnsaveEvent(ActionHandler[EventArguments]):
    kind = "event.unsave"
    tool_name = "request_unsave_event"
    description = "Offer to remove an event from the user's saved events."
    arguments = EventArguments
    permissions = frozenset({"activities.read"})
    audited = False

    async def prepare(self, db, actor, arguments):
        event = await opportunities_service.volunteer_event_detail(
            db, arguments.event_id, actor.user_id
        )
        if not await event_repo.get_saved_event(db, arguments.event_id, actor.user_id):
            raise ActionRejected("This event isn't in your saved events.")
        return ActionPreview(
            title=f"Remove {event.title} from saved events",
            summary="Your registration, if any, is not affected.",
            confirm_label="Remove",
            details=_details(event),
        )

    async def execute(self, db, actor, arguments, settings: Settings):
        await opportunities_service.unsave_volunteer_event(
            db, arguments.event_id, actor.user_id
        )
        return ActionOutcome("Removed from your saved events.")
