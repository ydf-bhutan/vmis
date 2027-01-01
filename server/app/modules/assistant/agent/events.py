"""Typed events that originate in the server, never in model text."""

from dataclasses import dataclass

from app.modules.assistant.actions.schemas import ActionRead

# The custom LangGraph stream payload type a proposal tool writes.
ACTION_EVENT = "vimo_action"


@dataclass(frozen=True)
class ActionProposed:
    """A confirmation card the client renders under the current reply."""

    action: ActionRead


@dataclass(frozen=True)
class ToolProgress:
    """A short, server-written label for the lookup the reply is waiting on."""

    label: str


@dataclass(frozen=True)
class LookupsFinished:
    """Every requested lookup has returned; the model is composing its reply."""


# Written here rather than by the model, so a label can never carry record text.
PROGRESS_LABELS = {
    "search_knowledge_base": "Searching the Knowledge Base",
    "get_my_daily_brief": "Checking what needs your attention",
    "find_volunteer_opportunities": "Looking for events you can join",
    "get_event_details": "Reading the event details",
    "list_my_events": "Checking your events",
    "get_my_service_progress": "Checking your service hours",
    "list_my_certificates": "Finding your certificates",
    "check_my_notifications": "Checking your notifications",
    "read_announcements": "Reading your announcements",
    "read_announcement": "Reading the announcement",
    "search_resource_library": "Searching the Resource Library",
    "list_managed_events": "Checking the events you manage",
    "get_managed_event_overview": "Reading the event overview",
    "summarize_event_feedback": "Reading the event feedback",
    "prepare_event_report": "Gathering facts for the event report",
    "read_vmis_reports": "Reading live reports",
}


def progress_for(tool_name: str) -> ToolProgress:
    if tool_name.startswith("request_"):
        return ToolProgress("Preparing a change for you to confirm")
    return ToolProgress(PROGRESS_LABELS.get(tool_name, "Checking VMIS"))
