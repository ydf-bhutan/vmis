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
    (re.compile(rf"^/dashboard/announcements/{_UUID}$"), "announcement"),
)
_RECORD_NAMES = {
    "volunteer_event": ("event_id", "this event"),
    "managed_event": ("event_id", "this event"),
    "announcement": ("announcement_id", "this announcement"),
}
_PAGES = {
    "/dashboard/volunteer-events": "event_opportunities",
    "/dashboard/my-participation": "my_participation",
    "/dashboard/volunteer-progress": "service_progress",
    "/dashboard/notifications": "notifications",
    "/dashboard/announcements": "announcements",
    "/dashboard/resources": "resource_library",
    "/dashboard/events": "managed_events",
    "/dashboard": "overview",
    "/dashboard/profile": "profile",
    "/dashboard/my-organizations": "my_organizations",
    "/dashboard/my-skills-achievements": "my_skills",
    "/dashboard/event-calendar": "event_calendar",
    "/dashboard/reports": "reports",
    "/dashboard/settings": "account_settings",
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
    "announcement": "an announcement",
    "overview": "the dashboard overview",
    "profile": "their profile",
    "my_organizations": "their Organizations / Institutions",
    "my_skills": "their skills and achievements",
    "event_calendar": "the event calendar",
    "reports": "the reports overview",
    "account_settings": "their account settings",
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
        field, phrase = _RECORD_NAMES[page.kind]
        text += f" Its {field} is {page.record_id}; use it when they say '{phrase}'."
    return text
