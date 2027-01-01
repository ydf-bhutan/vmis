"""One search over uploaded documents and the reviewed guides to VMIS."""

import asyncio
import logging
import uuid
from collections.abc import Collection

from fastapi import HTTPException
from pydantic import BaseModel, Field

from app.db.session import get_session_factory
from app.modules.assistant.agent.context import AgentContext, ToolError, live_actor
from app.modules.assistant.services import knowledge_evidence, observability
from app.modules.assistant.services.capability_access import Capability
from app.modules.assistant.services.knowledge_answer import Passage, page_label
from app.modules.assistant.services.knowledge_evidence import Line, Source
from app.modules.assistant.tools.common import vimo_tool
from app.modules.assistant.tools.registry import ToolSpec
from app.modules.knowledge.repositories import search as sections
from app.modules.knowledge.repositories.search import FoundSection
from app.modules.knowledge.services.guides import (
    CurrentGuide,
    search_guides,
    usable_guides,
)
from app.modules.knowledge.services.search import fuse, question_vector, spread
from app.modules.knowledge.services.search import search as search_documents
from app.modules.roles.repositories.roles import audience_role_ids

logger = logging.getLogger("uvicorn.error")
NAME = "search_knowledge_base"
# Searching and the evidence check together; a slow model needs most of it.
SECONDS = 60
MAX_PASSAGES = 3
MAX_GUIDES = 3
# What the evidence step reads; each section has at most 4,000 characters.
MAX_SECTIONS = 6
MAX_SEARCHED_GUIDES = 6
MAX_QUESTION = 300
MISSED = (
    "Nothing in the Knowledge Base answers this. Say that you could not find it. Do "
    "not answer from what you remember, and do not guess."
)


class KnowledgeQuery(BaseModel):
    question: str = Field(
        min_length=2,
        max_length=MAX_QUESTION,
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


async def _find_guides(
    question: str, permissions: Collection[str], vector: list[float] | None
) -> list[CurrentGuide]:
    async with get_session_factory()() as db:
        guides = await usable_guides(db, permissions)
        return await search_guides(db, guides.values(), question, vector)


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


async def _find(
    context: AgentContext,
    question: str,
    permissions: Collection[str],
    role_ids: Collection[uuid.UUID],
) -> tuple[list[FoundSection], list[CurrentGuide], bool]:
    """Search with the model's wording and, when it differs, the user's own.

    A model sometimes adds words that lead the search away from the answer.
    """
    wordings = [question]
    asked = context.question.strip()[:MAX_QUESTION]
    if len(asked) > 1 and asked.casefold() != question.casefold():
        wordings.append(asked)

    async def one(wording: str):
        vector = await question_vector(context.settings, context.http, wording)
        return await asyncio.gather(
            _find_guides(wording, permissions, vector),
            search_documents(
                get_session_factory(),
                context.settings,
                context.http,
                wording,
                role_ids=role_ids,
                vector=vector,
            ),
        )

    results = await asyncio.gather(*(one(wording) for wording in wordings))
    guides = {guide.id: guide for found, _ in results for guide in found}
    by_id = {item.id: item for _, found in results for item in found.sections}
    return (
        spread(
            [
                by_id[key]
                for key in fuse(*([item.id for item in r.sections] for _, r in results))
            ],
            MAX_SECTIONS,
        ),
        [guides[key] for key in fuse(*([item.id for item in g] for g, _ in results))][
            :MAX_SEARCHED_GUIDES
        ],
        all(found.by_meaning for _, found in results),
    )


async def look_up(context: AgentContext, question: str) -> dict | None:
    """What answers the question, for the model. None when nothing does."""
    # Authorize before sending the question to the embedding service.
    async with live_actor(context, Capability.GUIDANCE) as actor:
        permissions = set(actor.permissions)
        role_ids = await audience_role_ids(actor.db, actor.user_id)
    with observability.retrieval(
        question,
        semantic_requested=True,
        parent_run_id=observability.tool_parent_run_id(),
    ) as span:
        found, guides, by_meaning = await _find(
            context, question, permissions, role_ids
        )
        sources = [Source(_label(section), section.content) for section in found] + [
            Source(f"VMIS guide: {guide.title}", guide.content) for guide in guides
        ]
        chosen = await _choose(context, question, sources) if sources else {}
        kept = [section for index, section in enumerate(found) if index in chosen]
        # Grants, roles and publishing can change while the search runs.
        async with live_actor(context, Capability.GUIDANCE) as actor:
            usable = await usable_guides(actor.db, actor.permissions)
            kept = (
                await sections.load_sections(
                    actor.db,
                    [section.id for section in kept[:MAX_PASSAGES]],
                    await audience_role_ids(actor.db, actor.user_id),
                )
                if kept
                else []
            )
        guides = [
            usable[guide.id]
            for index, guide in enumerate(guides, start=len(found))
            if index in chosen and guide.id in usable
        ][:MAX_GUIDES]
        position = {section.id: index for index, section in enumerate(found)}
        passages = [_passage(section, chosen[position[section.id]]) for section in kept]
        context.evidence.guides.update((guide.id, guide.version) for guide in guides)
        context.evidence.documents.update(
            (str(section.document_id), str(section.version_id)) for section in kept
        )
        context.record_knowledge(passages, {guide.url: guide.title for guide in guides})
        observability.update(
            span,
            output={
                "guides": [guide.id for guide in guides],
                "documents": [passage.source for passage in passages],
            },
            metadata={"sections_found": len(found), "documents_by_meaning": by_meaning},
        )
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
        result["guides"] = [
            {"title": guide.title, "content": guide.content, "url": guide.url}
            for guide in guides
        ]
    return result or None


def build(context: AgentContext):
    async def run(question: str):
        question = question.strip()
        if len(question) < 2:
            raise ToolError("Ask a question of 2 to 300 characters.")
        result = await look_up(context, question)
        if result is None:
            context.record_knowledge_miss()
            return MISSED
        return result

    return vimo_tool(
        context,
        name=NAME,
        description=(
            "Search the Knowledge Base: documents about YDF and Young Volunteers In "
            "Action (Y-VIA), such as policies, handbooks, safety rules, procedures, "
            "sample calendars, templates, programmes, allowances and equipment, and "
            "reviewed guides on how to use VMIS and where to find a page."
        ),
        args_schema=KnowledgeQuery,
        run=run,
        seconds=SECONDS,
    )


SPECS = (ToolSpec(NAME, Capability.GUIDANCE, build),)
