"""The allowlist of actions Vimo can propose. Unknown kinds are never executed."""

from types import MappingProxyType

from app.modules.assistant.actions.base import ActionHandler
from app.modules.assistant.actions.handlers.announcements import (
    CreateAnnouncementDraft,
)
from app.modules.assistant.actions.handlers.events import (
    JoinEventWaitlist,
    RegisterForEvent,
    SaveEvent,
    UnsaveEvent,
    WithdrawFromEvent,
)
from app.modules.assistant.actions.handlers.feedback import SubmitEventFeedback
from app.modules.assistant.actions.handlers.notifications import (
    MarkNotificationsRead,
)
from app.modules.assistant.actions.handlers.registration import (
    CloseEventRegistration,
    ReopenEventRegistration,
)

_HANDLERS: tuple[ActionHandler, ...] = (
    RegisterForEvent(),
    JoinEventWaitlist(),
    WithdrawFromEvent(),
    SaveEvent(),
    UnsaveEvent(),
    MarkNotificationsRead(),
    CreateAnnouncementDraft(),
    SubmitEventFeedback(),
    CloseEventRegistration(),
    ReopenEventRegistration(),
)

HANDLERS = MappingProxyType({handler.kind: handler for handler in _HANDLERS})

if len(HANDLERS) != len(_HANDLERS) or len(
    {handler.tool_name for handler in _HANDLERS}
) != len(_HANDLERS):
    raise RuntimeError("Vimo action kinds and tool names must be unique")
