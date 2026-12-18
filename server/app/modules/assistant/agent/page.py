"""Turn the client's current page path into a small, validated hint for the model.

Only recognised page shapes are used; the raw path never reaches the prompt.
"""

import re
import uuid

from app.modules.assistant.agent.context import PageContext

_UUID = r"([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})"
_RECORD_PAGES = (
    (
        re.compile(rf"^/dashboard/volunteer-events/{_UUID}(?:/[\w-]+)?$"),
        "volunteer_event",
    ),
    (re.compile(rf"^/dashboard/events/{_UUID}(?:/[\w-]+)*$"), "managed_event"),
)
_PAGES = {
    "/dashboard/volunteer-events": "event_opportunities",
    "/dashboard/my-participation": "my_participation",
    "/dashboard/volunteer-progress": "service_progress",
    "/dashboard/notifications": "notifications",
    "/dashboard/announcements": "announcements",
    "/dashboard/resources": "resource_library",
    "/dashboard/events": "managed_events",
}

DESCRIPTIONS = {
    "volunteer_event": "an event's participant page",
    "managed_event": "a managed event's page",
    "event_opportunities": "the event opportunities list",
    "my_participation": "their participation history",
    "service_progress": "their service progress",
    "notifications": "their notifications",
    "announcements": "announcements",
    "resource_library": "the Resource Library",
    "managed_events": "the events they manage",
}


def parse_page(path: str | None) -> PageContext | None:
    if not path:
        return None
    path = path.rstrip("/") or "/"
    for pattern, kind in _RECORD_PAGES:
        if match := pattern.fullmatch(path):
            return PageContext(kind, uuid.UUID(match[1]))
    page = _PAGES.get(path)
    return PageContext(page) if page else None


def describe(page: PageContext) -> str:
    text = f"The user opened Vimo from {DESCRIPTIONS[page.kind]}."
    if page.record_id:
        text += f" Its event_id is {page.record_id}; use it when they say 'this event'."
    return text
