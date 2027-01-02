"""The user's verified service hours, badges and certificates."""

from pydantic import BaseModel, Field

from app.modules.assistant.agent.context import (
    AgentContext,
    live_actor,
    require_permissions,
)
from app.modules.assistant.services.capability_access import Capability
from app.modules.assistant.tools.common import link, local_time, vimo_tool
from app.modules.assistant.tools.registry import ToolSpec
from app.modules.events.services import certificate_records as certificate_issuance
from app.modules.files.policies.access import FileActor
from app.modules.files.services.files import FileService
from app.modules.service_hours.services import volunteer_progress as service_hours

HOURS = "hours.read"
PROFILE = "profile.read"


class NoArguments(BaseModel):
    pass


class CertificateQuery(BaseModel):
    limit: int = Field(default=5, ge=1, le=10)


def build_progress(context: AgentContext):
    async def run():
        async with live_actor(context, Capability.PERSONAL) as actor:
            require_permissions(actor, HOURS)
            overview = await service_hours.my_service_hours(
                actor.db,
                actor.user_id,
                FileService(actor.db, context.settings),
                FileActor(actor.user_id, actor.permissions),
            )
        next_badge = next(
            (step for step in overview.journey if not step.is_earned), None
        )
        return {
            # False for administrators while Event Settings keeps them from earning.
            "can_earn_hours_and_badges": overview.can_earn,
            "verified_volunteer_hours": overview.verified_hours,
            "coordinator_hours": overview.coordinator_hours,
            "total_hours": overview.combined_hours,
            "pending_hours": overview.pending_hours,
            "badges_count_verified_volunteer_hours_only": True,
            "badges_earned": [
                {
                    "name": badge.name,
                    "threshold_hours": badge.threshold_hours,
                    "awarded": local_time(badge.awarded_at),
                    "certificate": badge.certificate_status,
                }
                for badge in overview.badges
            ],
            "next_badge": (
                {
                    "name": next_badge.name,
                    "threshold_hours": next_badge.threshold_hours,
                    "remaining_hours": next_badge.remaining_hours,
                    "progress_percent": next_badge.progress_percent,
                    "awarded": next_badge.award_method.lower(),
                }
                if next_badge
                else None
            ),
            "recent_hours": [
                {
                    "event": entry.event_title,
                    "hours": entry.hours,
                    "status": entry.status,
                    "date": local_time(entry.event_start_at),
                }
                for entry in overview.entries[:5]
            ],
            "progress_page": link("Service progress", "/dashboard/volunteer-progress"),
        }

    return vimo_tool(
        context,
        name="get_my_service_progress",
        description=(
            "Read the user's verified and pending service hours, earned badges and "
            "progress toward the next badge."
        ),
        args_schema=NoArguments,
        run=run,
    )


def build_certificates(context: AgentContext):
    async def run(limit: int):
        async with live_actor(context, Capability.PERSONAL) as actor:
            require_permissions(actor, PROFILE)
            rows, total = await certificate_issuance.list_owned_certificates(
                actor.db, actor.user_id, offset=0, limit=limit
            )
        return {
            "total_certificates": total,
            "certificates": [
                {
                    "title": row["title"],
                    "kind": row["kind"].lower(),
                    "event": row.get("event_title"),
                    "badge": row.get("badge_name"),
                    "issued": local_time(row["issued_at"]),
                }
                for row in rows
            ],
            "certificates_page": link("My profile", "/dashboard/profile"),
        }

    return vimo_tool(
        context,
        name="list_my_certificates",
        description=(
            "List the user's issued participation and badge certificates. Downloads "
            "happen in the certificates section of their profile."
        ),
        args_schema=CertificateQuery,
        run=run,
    )


SPECS = (
    ToolSpec(
        "get_my_service_progress",
        Capability.PERSONAL,
        build_progress,
        permissions=(HOURS,),
    ),
    ToolSpec(
        "list_my_certificates",
        Capability.PERSONAL,
        build_certificates,
        permissions=(PROFILE,),
    ),
)
