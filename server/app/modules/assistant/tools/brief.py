"""A role-aware digest of what needs the user's attention today."""

from pydantic import BaseModel

from app.modules.announcements.repositories import announcements as announcement_repo
from app.modules.announcements.services.audience import actor_scope
from app.modules.assistant.agent.context import AgentContext, LiveActor, live_actor
from app.modules.assistant.services.capability_access import Capability
from app.modules.assistant.tools import projections
from app.modules.assistant.tools.common import link, vimo_tool
from app.modules.assistant.tools.registry import ToolSpec
from app.modules.events.repositories import events as event_repo
from app.modules.events.services import event_access as event_access_service
from app.modules.events.services import participation as participation_service
from app.modules.files.policies.access import FileActor
from app.modules.files.services.files import FileService
from app.modules.notifications.repositories import inbox as notification_repo
from app.shared.responses import PaginationParams


class NoArguments(BaseModel):
    pass


async def personal_items(context: AgentContext, actor: LiveActor) -> dict:
    db, user_id = actor.db, actor.user_id
    brief: dict = {
        "unread_notifications": await notification_repo.unread_count(db, user_id)
    }
    scope = await actor_scope(
        FileService(db, context.settings), FileActor(user_id, actor.permissions)
    )
    since = await announcement_repo.unread_since(db, user_id)
    brief["unread_announcements"], *_ = await announcement_repo.feed(
        db, user_id, scope, since=since, limit=1
    )
    if "activities.read" in actor.permissions:
        summary = await participation_service.my_participation_summary(db, user_id)
        upcoming, _ = await participation_service.list_my_participation(
            db,
            user_id,
            PaginationParams(page=1, page_size=3),
            period="UPCOMING",
            search=None,
        )
        brief["upcoming_events"] = summary.upcoming_events
        brief["attendance_days_awaiting_confirmation"] = (
            summary.attendance_days_awaiting_confirmation
        )
        brief["next_events"] = [projections.participation(item) for item in upcoming]
    return brief


async def coordination_items(actor: LiveActor) -> dict:
    is_admin, can_review = await event_access_service.event_visibility_context(
        actor.db, actor.user_id
    )
    managed = await event_repo.summary(
        actor.db, actor_id=actor.user_id, is_admin=is_admin, mine=True
    )
    items = {
        "my_events_open": managed.open + managed.full,
        "my_events_awaiting_approval": managed.awaiting_approval,
        "my_attendance_records_to_review": managed.attendance_to_review,
        "events_page": link("Events", "/dashboard/events"),
    }
    if can_review:
        reviewable = await event_repo.summary(
            actor.db, actor_id=actor.user_id, is_admin=is_admin, can_review=True
        )
        items["events_awaiting_your_approval"] = reviewable.awaiting_approval
    return items


def build(context: AgentContext):
    async def run():
        async with live_actor(context, Capability.PERSONAL) as actor:
            brief = await personal_items(context, actor)
            if (
                context.can(Capability.COORDINATION)
                and "events.read" in actor.permissions
            ):
                # Coordination counts follow the same live capability gate.
                async with live_actor(context, Capability.COORDINATION) as coordinator:
                    brief["coordination"] = await coordination_items(coordinator)
        return brief

    return vimo_tool(
        context,
        name="get_my_daily_brief",
        description=(
            "Summarize what needs the user's attention: upcoming events, attendance "
            "awaiting confirmation, unread notifications and announcements, and for "
            "event organizers, approvals and attendance to review."
        ),
        args_schema=NoArguments,
        run=run,
    )


SPECS = (ToolSpec("get_my_daily_brief", Capability.PERSONAL, build),)
