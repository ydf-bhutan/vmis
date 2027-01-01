"""One search over uploaded documents and the reviewed guides to VMIS."""

import asyncio
import logging
import uuid
from collections.abc import Collection
from dataclasses import replace

from fastapi import HTTPException
from pydantic import BaseModel, Field

from app.db.session import get_session_factory
from app.modules.assistant.agent.context import AgentContext, ToolError, live_actor
from app.modules.assistant.services import knowledge_evidence, observability
from app.modules.assistant.services.capability_access import Capability
from app.modules.assistant.services.contact_details import (
    asks_for_contact,
    without_contacts,
)
from app.modules.assistant.services.follow_up import complete_question
from app.modules.assistant.services.knowledge_answer import Passage, page_label
from app.modules.assistant.services.knowledge_evidence import Line, Source
from app.modules.assistant.tools.common import vimo_tool
from app.modules.assistant.tools.registry import ToolSpec
from app.modules.knowledge.constants import CONTENTS
from app.modules.knowledge.repositories import search as sections
from app.modules.knowledge.repositories.search import FoundSection, OutlineEntry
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
# Text of documents the model answers from, in characters: about 3,500 tokens. Broad
# questions need several sections; one is always given.
ANSWER_CHARACTERS = 14_000
# A document up to this long is given to the model as a whole.
SHORT_DOCUMENT = 8000
# A document up to this long is checked for the answer as a whole, so nothing is missing
# around a match. In a longer one the sections next to a match are checked as well.
MEDIUM_DOCUMENT = 20_000
MAX_GUIDES = 3
# In characters, when only a heading was chosen as the answer.
TEXT_BELOW_HEADING = 800
# What the evidence step reads; each section has at most 4,000 characters.
MAX_SECTIONS = 6
READ_CHARACTERS = 24_000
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


def _headings(section: FoundSection) -> list[str]:
    """The headings above a section, without the title of the document."""
    headings = section.headings
    if headings and headings[0].casefold() == section.title.casefold():
        return headings[1:]
    return headings


def _evidence(section: FoundSection) -> str:
    """The text whose lines can be chosen, with the headings above it as the first.

    Often only a heading says what the text is about: "Languages > Dzongkha" above
    "Mother tongue", or "90 springs by 2040" on a poster.
    """
    path = " > ".join(_headings(section))
    return f"{path}\n{section.content}" if path else section.content


def _quote(section: FoundSection, lines: list[Line]) -> str:
    """The chosen lines. A heading alone means the text below it."""
    if _headings(section) and len(lines) == 1:
        every = knowledge_evidence.split_lines(_evidence(section))
        if lines[0] == every[0]:
            room = TEXT_BELOW_HEADING
            lines = every[:1]
            for line in every[1:]:
                room -= len(line.text)
                if room < 0:
                    break
                lines.append(line)
    return knowledge_evidence.excerpt(lines)


def _passage(section: FoundSection, quote: str) -> Passage:
    headings = _headings(section)
    return Passage(
        title=section.title,
        section=headings[-1] if headings and headings != [CONTENTS] else "",
        pages=page_label(section.page_start, section.page_end),
        text=section.content,
        quote=quote,
    )


def _without_contacts(section: FoundSection) -> FoundSection:
    return replace(section, content=without_contacts(section.content))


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


async def _with_surroundings(
    found: list[FoundSection], role_ids: Collection[uuid.UUID]
) -> tuple[list[FoundSection], set[uuid.UUID]]:
    """Add what stands around the matches, as far as there is room.

    A list is often spread over sections under one heading, and a search returns only
    some of them. Also returns the documents that are short enough to answer from whole.
    """
    async with get_session_factory()() as db:
        outline = await sections.outlines(db, {item.version_id for item in found})
        room = READ_CHARACTERS - sum(len(item.content) for item in found)
        wanted = {item.id for item in found}
        short: set[uuid.UUID] = set()
        for version, entries in outline.items():
            size = sum(entry.characters for entry in entries)
            missing = [entry for entry in entries if entry.id not in wanted]
            extra = sum(entry.characters for entry in missing)
            if size > MEDIUM_DOCUMENT or extra > room:
                continue
            room -= extra
            wanted.update(entry.id for entry in missing)
            if size <= SHORT_DOCUMENT:
                short.add(version)
        for entry in _neighbours(found, outline):
            if entry.id not in wanted and entry.characters <= room:
                room -= entry.characters
                wanted.add(entry.id)
        # Documents in the order they were found, each in the order of its text.
        order = [
            entry.id
            for version in dict.fromkeys(item.version_id for item in found)
            for entry in outline.get(version, ())
            if entry.id in wanted
        ]
        rest = [item.id for item in found if item.id not in set(order)]
        return await sections.load_sections(db, [*order, *rest], role_ids), short


def _neighbours(
    found: list[FoundSection], outline: dict[uuid.UUID, list[OutlineEntry]]
) -> list[OutlineEntry]:
    """Sections under the same heading as a match, nearest first."""
    result: list[OutlineEntry] = []
    for section in found:
        entries = outline.get(section.version_id, [])
        place = next((e.position for e in entries if e.id == section.id), None)
        if place is None:
            continue
        parent = section.headings[:-1]
        result.extend(
            sorted(
                (e for e in entries if e.headings[: len(parent)] == parent),
                key=lambda entry: abs(entry.position - place),
            )
        )
    return result


def _for_answer(
    kept: list[FoundSection], whole: list[FoundSection], quotes: dict[uuid.UUID, str]
) -> list[dict[str, str]]:
    """What the model writes its reply from: the lines, with the text around them."""
    texts: dict[uuid.UUID, list[str]] = {}
    for section in whole:
        texts.setdefault(section.version_id, []).append(_evidence(section))
    result: list[dict[str, str]] = []
    done: set[uuid.UUID] = set()
    room = ANSWER_CHARACTERS - sum(
        len(quotes[item.id]) for item in kept if item.version_id not in texts
    )
    for section in kept:
        if section.version_id not in texts:
            entry = {
                "title": section.title,
                "section": " > ".join(_headings(section)),
                "lines_that_answer": quotes[section.id],
            }
            # Every line is given; the text around it only while there is room.
            if len(section.content) <= room:
                room -= len(section.content)
                entry["whole_section"] = section.content
            result.append(entry)
        elif section.version_id not in done:
            done.add(section.version_id)
            result.append(
                {
                    "title": section.title,
                    "lines_that_answer": "\n\n".join(
                        quotes[item.id]
                        for item in kept
                        if item.version_id == section.version_id
                    ),
                    "whole_document": "\n\n".join(texts[section.version_id]),
                }
            )
    return result


async def _complete(context: AgentContext, question: str) -> str:
    """A follow-up needs the names from earlier in the chat before it can be searched."""
    if question.casefold() != context.question.strip()[:MAX_QUESTION].casefold():
        # The model already wrote it out.
        return question
    return await complete_question(
        context.config, context.http, context.history, question, MAX_QUESTION
    )


async def look_up(context: AgentContext, question: str) -> dict | None:
    """What answers the question, for the model. None when nothing does."""
    # Authorize before sending the question to the embedding service.
    async with live_actor(context, Capability.GUIDANCE) as actor:
        permissions = set(actor.permissions)
        role_ids = await audience_role_ids(actor.db, actor.user_id)
    question = await _complete(context, question)
    private = not asks_for_contact(question, context.question)
    with observability.retrieval(
        question,
        semantic_requested=True,
        parent_run_id=observability.tool_parent_run_id(),
    ) as span:
        found, guides, by_meaning = await _find(
            context, question, permissions, role_ids
        )
        found, whole = (
            await _with_surroundings(found, role_ids) if found else (found, set())
        )
        if private:
            found = [_without_contacts(section) for section in found]
        sources = [Source(section.title, _evidence(section)) for section in found] + [
            Source(f"VMIS guide: {guide.title}", guide.content) for guide in guides
        ]
        chosen = await _choose(context, question, sources) if sources else {}
        kept = [section for index, section in enumerate(found) if index in chosen]
        # Grants, roles and publishing can change while the search runs.
        async with live_actor(context, Capability.GUIDANCE) as actor:
            usable = await usable_guides(actor.db, actor.permissions)
            around = whole & {section.version_id for section in kept}
            wanted = [
                section.id
                for section in found
                if section in kept or section.version_id in around
            ]
            current = (
                await sections.load_sections(
                    actor.db,
                    wanted,
                    await audience_role_ids(actor.db, actor.user_id),
                )
                if wanted
                else []
            )
            if private:
                current = [_without_contacts(section) for section in current]
            used = {section.id for section in kept}
            kept = [section for section in current if section.id in used]
        guides = [
            usable[guide.id]
            for index, guide in enumerate(guides, start=len(found))
            if index in chosen and guide.id in usable
        ][:MAX_GUIDES]
        quotes = {
            section.id: _quote(section, chosen[index])
            for index, section in enumerate(found)
            if index in chosen
        }
        passages = [_passage(section, quotes[section.id]) for section in kept]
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
        result["documents"] = _for_answer(
            kept, [item for item in current if item.version_id in whole], quotes
        )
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
