"""Volunteer event discovery: search opportunities and read one event."""

from typing import Literal
from uuid import UUID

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
from app.modules.events.services import opportunities as event_service
from app.shared.responses import PaginationParams

BROWSE = "activities.read"


class OpportunitySearch(BaseModel):
    search: str | None = Field(
        default=None,
        max_length=120,
        description="Keywords from the title or description, such as 'tree planting'.",
    )
    saved_only: bool = Field(
        default=False, description="Only events the user saved for later."
    )
    participation_format: Literal["IN_PERSON", "VIRTUAL", "HYBRID"] | None = None
    limit: int = Field(default=5, ge=1, le=10)


class EventLookup(BaseModel):
    event_id: UUID = Field(description="The event_id returned by an earlier lookup.")


def build_search(context: AgentContext):
    async def run(
        search: str | None,
        saved_only: bool,
        participation_format: str | None,
        limit: int,
    ):
        async with live_actor(context, Capability.PERSONAL) as actor:
            require_permissions(actor, BROWSE)
            items, meta = await event_service.list_volunteer_opportunities(
                actor.db,
                actor.user_id,
                PaginationParams(page=1, page_size=limit),
                (search or "").strip() or None,
                saved_only=saved_only,
                participation_format=participation_format,
            )
        return {
            "total_matches": meta.total_items,
            "events": [projections.opportunity(item) for item in items],
            "more": meta.total_items > len(items),
            "all_opportunities": {
                "label": "Browse events",
                "href": "/dashboard/volunteer-events",
            },
        }

    return vimo_tool(
        context,
        name="find_volunteer_opportunities",
        description=(
            "Search upcoming events the user can join, or their saved events. Returns "
            "dates in the event's local time, places left and the user's status."
        ),
        args_schema=OpportunitySearch,
        run=run,
    )


def build_detail(context: AgentContext):
    async def run(event_id: UUID):
        async with live_actor(context, Capability.PERSONAL) as actor:
            require_permissions(actor, BROWSE)
            detail = await event_service.volunteer_event_detail(
                actor.db, event_id, actor.user_id
            )
        return projections.volunteer_event(detail)

    return vimo_tool(
        context,
        name="get_event_details",
        description=(
            "Read one event as a participant sees it: schedule, venue, requirements, "
            "places and the user's own registration, attendance and certificate."
        ),
        args_schema=EventLookup,
        run=run,
    )


SPECS = (
    ToolSpec(
        "find_volunteer_opportunities",
        Capability.PERSONAL,
        build_search,
        permissions=(BROWSE,),
    ),
    ToolSpec(
        "get_event_details", Capability.PERSONAL, build_detail, permissions=(BROWSE,)
    ),
)
