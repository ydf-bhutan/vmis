"""Typed events that originate in the server, never in model text."""

from dataclasses import dataclass

from app.modules.assistant.actions.schemas import ActionRead

# The custom LangGraph stream payload type a proposal tool writes.
ACTION_EVENT = "vimo_action"


@dataclass(frozen=True)
class ActionProposed:
    """A confirmation card the client renders under the current reply."""

    action: ActionRead
