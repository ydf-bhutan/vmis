from datetime import UTC, datetime

from app.modules.events.models import Event


def event_status(event: Event, registered_count: int) -> str:
    if event.status == "OPEN":
        if event.end_at and event.end_at <= datetime.now(UTC):
            return "COMPLETED"
        if event.capacity is not None and registered_count >= event.capacity:
            return "FULL"
    return event.status
