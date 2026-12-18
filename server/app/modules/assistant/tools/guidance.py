"""Reviewed platform guidance: how to use VMIS, with allowlisted page links."""

from pydantic import BaseModel, Field

from app.modules.assistant.agent.context import AgentContext, ToolError, live_actor
from app.modules.assistant.guidance import embeddings, search
from app.modules.assistant.services import observability
from app.modules.assistant.services.capability_access import Capability
from app.modules.assistant.tools.common import vimo_tool
from app.modules.assistant.tools.registry import ToolSpec


class GuideQuery(BaseModel):
    query: str = Field(
        min_length=2,
        max_length=250,
        description="Short topic keywords without personal details.",
    )


def build(context: AgentContext):
    async def run(query: str):
        query = query.strip()
        if len(query) < 2:
            raise ToolError("Enter a platform question between 2 and 250 characters.")
        # Authorize before sending the question to the embedding service.
        async with live_actor(context, Capability.GUIDANCE) as actor:
            permissions = set(actor.permissions)
        with observability.retrieval(
            query,
            semantic_requested=True,
            parent_run_id=observability.tool_parent_run_id(),
        ) as span:
            vector = None
            try:
                vector = (
                    await embeddings.embed(
                        context.http, context.settings, [query], query=True
                    )
                )[0]
            except embeddings.EmbeddingUnavailable:
                pass
            diagnostics: dict = {}
            guides = await search.search_guides(
                context.http,
                context.settings,
                query,
                permissions,
                vector,
                diagnostics=diagnostics,
            )
            # Grants can change while the search runs; filter with current ones.
            async with live_actor(context, Capability.GUIDANCE) as actor:
                current = set(actor.permissions)
            allowed_ids = {
                guide.id for guide in search.GUIDES if search.allowed(guide, current)
            }
            guides = [guide for guide in guides if guide["id"] in allowed_ids]
            returned = {guide["id"] for guide in guides}
            context.evidence.guides.update(
                (guide.id, guide.version)
                for guide in search.GUIDES
                if guide.id in returned
            )
            for key in ("semantic_scores", "keyword_ranks"):
                if key in diagnostics:
                    diagnostics[key] = {
                        k: v for k, v in diagnostics[key].items() if k in allowed_ids
                    }
            observability.update(
                span,
                output=guides,
                metadata={**diagnostics, "embedding_available": vector is not None},
            )
        if not guides:
            return (
                "No reviewed guide is available for this question. Ask for "
                "clarification or say you cannot find reliable instructions."
            )
        return {"guides": guides}

    return vimo_tool(
        context,
        name="search_platform_guides",
        description=(
            "Find reviewed VMIS instructions and approved page links for how to use "
            "the platform, profile and account settings, or to find where a page is."
        ),
        args_schema=GuideQuery,
        run=run,
    )


SPECS = (ToolSpec("search_platform_guides", Capability.GUIDANCE, build),)
