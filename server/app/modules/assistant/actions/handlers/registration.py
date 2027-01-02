"""Close or reopen registration for an event the user manages."""

from app.core.config import Settings
from app.modules.assistant.actions.base import (
    ActionHandler,
    ActionOutcome,
    ActionPreview,
)
from app.modules.assistant.actions.handlers.events import EventArguments
from app.modules.assistant.services.capability_access import Capability
from app.modules.assistant.tools.common import local_time
from app.modules.events.services import event_lifecycle


class _RegistrationChange(ActionHandler[EventArguments]):
    arguments = EventArguments
    permissions = frozenset({"events.update"})
    capability = Capability.COORDINATION


class CloseEventRegistration(_RegistrationChange):
    kind = "event.close_registration"
    tool_name = "request_close_registration"
    description = (
        "Offer to stop new registrations now for an upcoming event the user manages. "
        "The user must confirm before anything changes."
    )

    async def prepare(self, db, actor, arguments):
        event, deadline = await event_lifecycle.check_registration_change(
            db, arguments.event_id, actor.user_id, reopen=False
        )
        return ActionPreview(
            title=f"Close registration for {event.title}",
            summary="No one else can register. Current registrations and the waitlist "
            "stay, and you can reopen it before the original deadline.",
            confirm_label="Close registration",
            details=[
                ("Event", event.title),
                ("Original deadline", local_time(deadline, event.timezone_name) or ""),
            ],
        )

    async def execute(self, db, actor, arguments, settings: Settings):
        await event_lifecycle.close_event_registration(
            db, arguments.event_id, actor.user_id
        )
        return ActionOutcome(
            "Registration is closed.",
            f"/dashboard/events/{arguments.event_id}",
            "Open event",
        )


class ReopenEventRegistration(_RegistrationChange):
    kind = "event.reopen_registration"
    tool_name = "request_reopen_registration"
    description = (
        "Offer to reopen registration that was closed early for an event the user "
        "manages. The user must confirm before anything changes."
    )

    async def prepare(self, db, actor, arguments):
        event, deadline = await event_lifecycle.check_registration_change(
            db, arguments.event_id, actor.user_id, reopen=True
        )
        return ActionPreview(
            title=f"Reopen registration for {event.title}",
            summary="Volunteers can register again until the original deadline.",
            confirm_label="Reopen registration",
            details=[
                ("Event", event.title),
                ("Open until", local_time(deadline, event.timezone_name) or ""),
            ],
        )

    async def execute(self, db, actor, arguments, settings: Settings):
        await event_lifecycle.reopen_event_registration(
            db, arguments.event_id, actor.user_id
        )
        return ActionOutcome(
            "Registration is open again.",
            f"/dashboard/events/{arguments.event_id}",
            "Open event",
        )
