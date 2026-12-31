"""Search the Resource Library the user can access."""

from typing import Literal

from pydantic import BaseModel, Field

from app.modules.assistant.agent.context import AgentContext, live_actor
from app.modules.assistant.services.capability_access import Capability
from app.modules.assistant.tools.common import link, vimo_tool
from app.modules.assistant.tools.registry import ToolSpec
from app.modules.resources.repositories import resources as resource_repo
from app.modules.resources.services import resources as resource_service
from app.modules.roles.repositories.roles import audience_role_ids
from app.shared.responses import PaginationParams

MaterialType = Literal["DOCUMENTS", "VIDEOS", "PLATFORMS", "ANY"]


class ResourceSearch(BaseModel):
    search: str | None = Field(
        default=None, max_length=120, description="Topic keywords, such as 'first aid'."
    )
    material_type: MaterialType | None = None
    limit: int = Field(default=5, ge=1, le=8)


def build(context: AgentContext):
    async def run(search: str | None, material_type: MaterialType | None, limit: int):
        async with live_actor(context, Capability.PERSONAL) as actor:
            # Only active material: Vimo answers what a reader can use today.
            rows, meta = await resource_repo.list_rows(
                actor.db,
                PaginationParams(page=1, page_size=limit),
                manage="resources.read" in actor.permissions,
                role_ids=await audience_role_ids(actor.db, actor.user_id),
                search=(search or "").strip() or None,
                status="ACTIVE",
                category_id=None,
                sort_by="resource_date",
                sort_order="desc",
                material_type=material_type,
            )
            items = [await resource_service.summary(actor.db, row) for row in rows]
        return {
            "total_matches": meta.total_items,
            "resources": [
                {
                    "name": item.name,
                    "category": item.category.name,
                    "date": item.resource_date,
                    "attachments": item.attachment_count,
                    "has_video": item.youtube_video_id is not None,
                    "has_learning_platform": item.learning_platform_url is not None,
                    "link": link("Open resource", f"/dashboard/resources/{item.id}"),
                }
                for item in items
            ],
            "library_page": link("Resource Library", "/dashboard/resources"),
        }

    return vimo_tool(
        context,
        name="search_resource_library",
        description=(
            "Search active Resource Library documents, videos and learning platforms "
            "available to the user."
        ),
        args_schema=ResourceSearch,
        run=run,
    )


SPECS = (ToolSpec("search_resource_library", Capability.PERSONAL, build),)
