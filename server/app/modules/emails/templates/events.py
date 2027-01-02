"""Event emails."""

from datetime import datetime
from zoneinfo import ZoneInfo

from app.modules.announcements.services.sanitizer import visible_text
from app.modules.emails.templates.formatting import (
    PREFERENCES_NOTE,
    EmailTemplate,
    long_date,
    time,
)
from app.modules.emails.templates.notifications import NOTIFICATION_COPY


def event_reminders_email(
    events: list[tuple[tuple[tuple[str, str], ...], str]],
) -> EmailTemplate:
    """One reminder for several (facts, event link) pairs."""
    copy = NOTIFICATION_COPY["EVENT_ATTENDANCE_SCAN_REMINDER"]
    title = f"You have {len(events)} events coming up"
    items = []
    for facts, url in events:
        (_, name), *details = facts
        items.append(
            ("\n".join([name, *(f"{key}: {value}" for key, value in details)]), url)
        )
    return EmailTemplate(
        subject=title,
        title=title,
        preheader="Check the times and places for your upcoming events.",
        paragraphs=("This is a reminder of your upcoming events.", *copy.paragraphs),
        items=tuple(items),
        steps=(
            "Scan the event QR code when you arrive at each event to check in.",
            *copy.steps[1:],
        ),
        steps_title=copy.steps_title,
        note=PREFERENCES_NOTE,
    )


def event_facts(
    title: str,
    start_at: datetime | None,
    end_at: datetime | None,
    timezone_name: str,
    participation_format: str,
    venue_name: str | None,
    address: str | None,
) -> tuple[tuple[str, str], ...]:
    facts = [("Event", title)]
    if start_at:
        zone = ZoneInfo(timezone_name)
        start = start_at.astimezone(zone)
        end = end_at.astimezone(zone) if end_at else None
        zone_label = "Bhutan time" if timezone_name == "Asia/Thimphu" else timezone_name
        if end and end.date() != start.date():
            facts += [
                ("Starts", f"{long_date(start)}, {time(start)} ({zone_label})"),
                ("Ends", f"{long_date(end)}, {time(end)} ({zone_label})"),
            ]
        else:
            hours = f"{time(start)} to {time(end)}" if end else time(start)
            facts += [
                ("Date", long_date(start)),
                ("Time", f"{hours} ({zone_label})"),
            ]
    place = ", ".join(
        dict.fromkeys(
            text
            for part in (venue_name, address)
            # Places are saved as formatted text.
            if part and (text := " ".join(visible_text(part).split()))
        )
    )
    if participation_format == "VIRTUAL":
        place = "Online"
    elif participation_format == "HYBRID":
        place = f"{place}, or online" if place else "In person or online"
    if place:
        facts.append(("Place", place))
    return tuple(facts)
