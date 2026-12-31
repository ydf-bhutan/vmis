"""One search over uploaded documents and the reviewed guides to VMIS."""

import asyncio
import logging

from fastapi import HTTPException
from pydantic import BaseModel, Field

from app.db.session import get_session_factory
from app.modules.assistant.agent.context import AgentContext, ToolError, live_actor
from app.modules.assistant.guidance import search
from app.modules.assistant.services import knowledge_evidence, observability
from app.modules.assistant.services.capability_access import Capability
from app.modules.assistant.services.knowledge_answer import Passage, page_label
from app.modules.assistant.services.knowledge_evidence import Line, Source
from app.modules.assistant.tools.common import vimo_tool
from app.modules.assistant.tools.registry import ToolSpec
from app.modules.knowledge.repositories import search as sections
from app.modules.knowledge.repositories.search import FoundSection
from app.modules.knowledge.services.search import question_vector
from app.modules.knowledge.services.search import search as search_documents
from app.modules.roles.repositories.roles import audience_role_ids

logger = logging.getLogger("uvicorn.error")
NAME = "search_knowledge_base"
# Searching and the evidence check together; a slow model needs most of it.
SECONDS = 60
MAX_PASSAGES = 3
MISSED = (
    "Nothing in the Knowledge Base answers this. Say that you could not find it. Do "
    "not answer from what you remember, and do not guess."
)


class KnowledgeQuery(BaseModel):
    question: str = Field(
        min_length=2,
        max_length=300,
        description=(
            "The user's question as one complete sentence, with names from earlier "
            "messages filled in and personal details left out."
        ),
    )


def _label(section: FoundSection) -> str:
    return " > ".join([section.title, *section.headings])


def _passage(section: FoundSection, lines: list[Line]) -> Passage:
    headings = section.headings
    if headings and headings[0].casefold() == section.title.casefold():
        headings = headings[1:]
    return Passage(
        title=section.title,
        section=headings[-1] if headings else "",
        pages=page_label(section.page_start, section.page_end),
        text=section.content,
        quote=knowledge_evidence.excerpt(lines),
    )


async def _choose(
    context: AgentContext, question: str, sources: list[Source]
) -> dict[int, list[Line]]:
    asked = context.question.strip()
    if asked and asked.casefold() != question.casefold():
        question = f"{question} (The user wrote: {asked[:500]})"
    try:
        return await knowledge_evidence.choose_lines(
            context.config, context.http, question, sources
        )
    except HTTPException:
        raise
    except Exception as exc:
        # Provider libraries raise their own types.
        # The class name only: messages can carry document text.
        logger.warning("vimo_evidence_unavailable error=%s", type(exc).__name__)
        raise ToolError(
            "The Knowledge Base could not be read just now. Say so and suggest trying "
            "again. Do not answer from what you remember."
        ) from exc


def build(context: AgentContext):
    async def run(question: str):
        question = question.strip()
        if len(question) < 2:
            raise ToolError("Ask a question of 2 to 300 characters.")
        # Authorize before sending the question to the embedding service.
        async with live_actor(context, Capability.GUIDANCE) as actor:
            permissions = set(actor.permissions)
            role_ids = await audience_role_ids(actor.db, actor.user_id)
        with observability.retrieval(
            question,
            semantic_requested=True,
            parent_run_id=observability.tool_parent_run_id(),
        ) as span:
            vector = await question_vector(context.settings, context.http, question)
            diagnostics: dict = {}
            guides, found = await asyncio.gather(
                search.search_guides(
                    context.http,
                    context.settings,
                    question,
                    permissions,
                    vector,
                    diagnostics=diagnostics,
                ),
                search_documents(
                    get_session_factory(),
                    context.settings,
                    context.http,
                    question,
                    role_ids=role_ids,
                    vector=vector,
                ),
            )
            sources = [
                Source(_label(section), section.content) for section in found.sections
            ] + [
                Source(f"VMIS guide: {guide['title']}", guide["content"])
                for guide in guides
            ]
            chosen = await _choose(context, question, sources) if sources else {}
            kept = [
                section
                for index, section in enumerate(found.sections)
                if index in chosen
            ][:MAX_PASSAGES]
            # Grants, roles and publishing can change while the search runs.
            async with live_actor(context, Capability.GUIDANCE) as actor:
                current = set(actor.permissions)
                kept = (
                    await sections.load_sections(
                        actor.db,
                        [section.id for section in kept],
                        await audience_role_ids(actor.db, actor.user_id),
                    )
                    if kept
                    else []
                )
            allowed = {
                guide.id: guide
                for guide in search.GUIDES
                if search.allowed(guide, current)
            }
            guides = [
                guide
                for index, guide in enumerate(guides, start=len(found.sections))
                if index in chosen and guide["id"] in allowed
            ]
            position = {section.id: i for i, section in enumerate(found.sections)}
            passages = [
                _passage(section, chosen[position[section.id]]) for section in kept
            ]
            context.evidence.guides.update(
                (guide["id"], allowed[guide["id"]].version) for guide in guides
            )
            context.evidence.documents.update(
                (str(section.document_id), str(section.version_id)) for section in kept
            )
            context.record_knowledge(
                passages, {guide["url"]: guide["title"] for guide in guides}
            )
            for key in ("semantic_scores", "keyword_ranks"):
                if key in diagnostics:
                    diagnostics[key] = {
                        k: v for k, v in diagnostics[key].items() if k in allowed
                    }
            observability.update(
                span,
                output={
                    "guides": [guide["id"] for guide in guides],
                    "documents": [passage.source for passage in passages],
                },
                metadata={
                    **diagnostics,
                    "embedding_available": vector is not None,
                    "sections_found": len(found.sections),
                    "documents_by_meaning": found.by_meaning,
                },
            )
        if not passages and not guides:
            return MISSED
        result: dict = {}
        if passages:
            result["documents"] = [
                {
                    "title": passage.title,
                    "section": passage.section,
                    "lines_that_answer": passage.quote,
                    "whole_section": passage.text,
                }
                for passage in passages
            ]
        if guides:
            result["guides"] = guides
        return result

    return vimo_tool(
        context,
        name=NAME,
        description=(
            "Search the Knowledge Base: documents about YDF and Young Volunteers In "
            "Action (Y-VIA), such as policies, handbooks, procedures, programmes, "
            "allowances and rules, and reviewed guides on how to use VMIS and where "
            "to find a page."
        ),
        args_schema=KnowledgeQuery,
        run=run,
        seconds=SECONDS,
    )


SPECS = (ToolSpec(NAME, Capability.GUIDANCE, build),)
