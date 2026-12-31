"""The user's own event registrations, schedule and attendance."""

from typing import Literal

from pydantic import BaseModel, Field

from app.modules.assistant.agent.context import (
    AgentContext,
    live_actor,
    require_permissions,
)
from app.modules.assistant.services.capability_access import Capability
from app.modules.assistant.tools import projections
from app.modules.assistant.tools.common import vimo_tool
from app.modules.assistant.tools.registry import ToolSpec
from app.modules.events.services import participation as event_service
from app.shared.responses import PaginationParams

BROWSE = "activities.read"
PERIODS = {"upcoming": "UPCOMING", "completed": "COMPLETED", "all": "ALL"}


class ParticipationQuery(BaseModel):
    period: Literal["upcoming", "completed", "all"] = "upcoming"
    search: str | None = Field(default=None, max_length=120)
    limit: int = Field(default=5, ge=1, le=10)


def build(context: AgentContext):
    async def run(period: str, search: str | None, limit: int):
        async with live_actor(context, Capability.PERSONAL) as actor:
            require_permissions(actor, BROWSE)
            items, meta = await event_service.list_my_participation(
                actor.db,
                actor.user_id,
                PaginationParams(page=1, page_size=limit),
                period=PERIODS[period],
                search=(search or "").strip() or None,
            )
            summary = await event_service.my_participation_summary(
                actor.db, actor.user_id
            )
        return {
            "period": period,
            "total_matches": meta.total_items,
            "upcoming_events": summary.upcoming_events,
            "attendance_days_awaiting_confirmation": (
                summary.attendance_days_awaiting_confirmation
            ),
            "events": [projections.participation(item) for item in items],
            "my_events_page": {
                "label": "My participation",
                "href": "/dashboard/my-participation",
            },
        }

    return vimo_tool(
        context,
        name="list_my_events",
        description=(
            "List events the user registered or waitlisted for, with attendance and "
            "feedback status. Use period 'upcoming' for their schedule."
        ),
        args_schema=ParticipationQuery,
        run=run,
    )


SPECS = (ToolSpec("list_my_events", Capability.PERSONAL, build, permissions=(BROWSE,)),)
