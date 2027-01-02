"""Vimo searches documents and guides with the person's own access."""

import json
import uuid
from unittest.mock import AsyncMock

import httpx
import pytest

from app.modules.assistant.agent import runner
from app.modules.assistant.providers import ProviderConfig
from app.modules.assistant.schemas.assistant import ChatMessage
from app.modules.assistant.services.capability_access import Capability
from app.modules.assistant.services.live_reply import LiveReply
from app.modules.assistant.tools import knowledge as tool
from app.modules.knowledge.repositories.search import FoundSection, OutlineEntry
from app.modules.knowledge.services import guides as platform_guides
from app.modules.knowledge.services.search import SearchResult
from tests.support.vimo import fake_live_actor, make_context

pytestmark = pytest.mark.asyncio
PASSWORD = platform_guides.combine(
    platform_guides.BY_ID["account.change_password"], None
)
PHOTO = platform_guides.combine(platform_guides.BY_ID["profile.edit_photo"], None)


def section(content="The lunch allowance is Nu. 250.", **changes):
    values = {
        "id": uuid.uuid4(),
        "document_id": uuid.uuid4(),
        "version_id": uuid.uuid4(),
        "title": "Meals guide",
        "headings": ["Meals guide", "Allowance"],
        "content": content,
        "page_start": 4,
        "page_end": 4,
    }
    return FoundSection(**(values | changes))


def set_guides(monkeypatch, guides=()):
    async def usable(_db, permissions):
        return {
            guide.id: guide
            for guide in guides
            if platform_guides.allowed(guide.original, permissions)
        }

    monkeypatch.setattr(tool, "_find_guides", AsyncMock(return_value=list(guides)))
    monkeypatch.setattr(tool, "usable_guides", usable)


def set_outline(monkeypatch, every):
    """All sections of the documents, in the order of the text."""
    outline = {}
    for position, item in enumerate(every):
        entry = OutlineEntry(item.id, position, item.headings, len(item.content))
        outline.setdefault(item.version_id, []).append(entry)
    monkeypatch.setattr(tool.sections, "outlines", AsyncMock(return_value=outline))


@pytest.fixture
def found(monkeypatch):
    """Set what the search finds, what is still allowed, and the lines chosen."""

    def prepare(*, sections=(), allowed=None, guides=(), lines="NONE", around=()):
        ask = AsyncMock(side_effect=lines if isinstance(lines, Exception) else None)
        ask.return_value = lines
        mocks = {
            "documents": AsyncMock(return_value=SearchResult(list(sections))),
            "ask": ask,
        }
        still = sections if allowed is None else allowed

        async def load(_db, ids, _roles):
            return [item for item in still if item.id in ids]

        monkeypatch.setattr(tool, "search_documents", mocks["documents"])
        monkeypatch.setattr(tool, "question_vector", AsyncMock(return_value=None))
        monkeypatch.setattr(tool, "audience_role_ids", AsyncMock(return_value={1}))
        monkeypatch.setattr(tool.sections, "load_sections", load)
        set_outline(monkeypatch, around)
        set_guides(monkeypatch, guides)
        monkeypatch.setattr(tool.knowledge_evidence, "_ask", ask)
        return mocks

    return prepare


async def ask(context, question="What is the lunch allowance?"):
    return await tool.build(context).ainvoke({"question": question})


async def test_a_document_answer_carries_its_lines_and_evidence(monkeypatch, found):
    item = section()
    mocks = found(sections=[item], lines="1.1, 1.2")
    context = make_context()
    context.question = "lunch money?"
    authenticate = fake_live_actor(monkeypatch, context)
    output = json.loads(await ask(context))
    assert output == {
        "documents": [
            {
                "title": "Meals guide",
                "section": "Allowance",
                "lines_that_answer": "Allowance\n\nThe lunch allowance is Nu. 250.",
                "whole_section": "The lunch allowance is Nu. 250.",
            }
        ]
    }
    # No internal identifier reaches the model.
    assert str(item.document_id) not in json.dumps(output)
    assert mocks["documents"].await_args.kwargs["role_ids"] == {1}
    assert "lunch money?" in mocks["ask"].await_args.args[3]
    assert authenticate.await_count == 2
    assert context.evidence.documents == {str(item.document_id): str(item.version_id)}
    assert context.evidence.passages[0].source == "Meals guide, Allowance, page 4"


async def test_a_guide_answers_without_a_document(monkeypatch, found):
    found(sections=[section()], guides=[PASSWORD], lines="2.1")
    context = make_context()
    fake_live_actor(monkeypatch, context)
    output = json.loads(await ask(context, "change my password"))
    assert output == {
        "guides": [
            {
                "title": PASSWORD.title,
                "content": PASSWORD.content,
                "url": "/dashboard/settings/security",
            }
        ]
    }
    assert context.evidence.guides == {PASSWORD.id: PASSWORD.version}
    assert not context.evidence.documents
    assert not context.evidence.passages and not context.evidence.knowledge_missed


async def test_lines_that_do_not_answer_are_reported_as_not_found(monkeypatch, found):
    found(sections=[section()], lines="NONE")
    context = make_context()
    fake_live_actor(monkeypatch, context)
    assert await ask(context) == tool.MISSED
    assert context.evidence.knowledge_missed
    assert not context.evidence.documents


async def test_nothing_found_skips_the_evidence_step(monkeypatch, found):
    mocks = found()
    context = make_context()
    fake_live_actor(monkeypatch, context)
    assert await ask(context) == tool.MISSED
    mocks["ask"].assert_not_awaited()


async def test_access_removed_during_the_search_reveals_nothing(monkeypatch, found):
    found(sections=[section()], allowed=[], guides=[PHOTO], lines="1.1, 2.1")
    context = make_context()
    fake_live_actor(
        monkeypatch,
        context,
        lambda count: (
            {"profile.read", "profile.update", "files.upload"} if count == 1 else set()
        ),
    )
    assert await ask(context) == tool.MISSED
    assert not context.evidence.documents and not context.evidence.guides


async def test_a_failed_evidence_step_is_not_an_answer(monkeypatch, found, caplog):
    found(sections=[section()], lines=RuntimeError("private text"))
    context = make_context()
    fake_live_actor(monkeypatch, context)
    output = await ask(context)
    assert "could not be read" in output
    assert "private text" not in output + caplog.text
    assert not context.evidence.documents


async def test_the_evidence_step_never_appears_in_the_reply(monkeypatch):
    context = make_context(capabilities={Capability.GUIDANCE})
    fake_live_actor(monkeypatch, context)
    item = section()

    async def load(*_args):
        return [item]

    for name, value in (
        ("search_documents", AsyncMock(return_value=SearchResult([item]))),
        ("question_vector", AsyncMock(return_value=None)),
        ("audience_role_ids", AsyncMock(return_value=set())),
    ):
        monkeypatch.setattr(tool, name, value)
    monkeypatch.setattr(tool.sections, "load_sections", load)
    set_outline(monkeypatch, ())
    set_guides(monkeypatch)
    bodies = []

    def handle(request):
        body = json.loads(request.content)
        bodies.append(body)
        if len(bodies) == 1:
            call = {
                "index": 0,
                "id": "call_1",
                "type": "function",
                "function": {
                    "name": tool.NAME,
                    "arguments": '{"question":"What is the lunch allowance?"}',
                },
            }
            delta, finish = {"role": "assistant", "tool_calls": [call]}, "tool_calls"
        elif len(bodies) == 2:
            delta, finish = {"role": "assistant", "content": "1.1"}, "stop"
        else:
            delta, finish = {"role": "assistant", "content": "Lunch is 250."}, "stop"
        if not body.get("stream"):
            message = {"choices": [{"index": 0, "message": delta}]}
            return httpx.Response(200, json=message)
        frame = {"choices": [{"index": 0, "delta": delta, "finish_reason": finish}]}
        return httpx.Response(
            200,
            content=f"data: {json.dumps(frame)}\n\ndata: [DONE]\n\n",
            headers={"content-type": "text/event-stream"},
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
        context.http = client
        config = ProviderConfig(
            "compatible", "test-model", "https://provider.example/v1", "synthetic"
        )
        context.config = config
        chunks = [
            chunk
            async for chunk in runner.stream_agent(
                config,
                [ChatMessage(role="user", content="lunch?")],
                client,
                context,
            )
            if isinstance(chunk, str)
        ]
    assert len(bodies) == 3
    assert "".join(chunks) == "Lunch is 250."
    assert context.evidence.passages


async def test_the_users_own_words_are_searched_too(monkeypatch, found):
    answer, other = section(), section("Bring your own cup.")
    # Both rank first for one wording, so their order is not fixed.
    mocks = found(sections=[answer, other], lines="1.1, 2.1")
    searched = []

    async def search(_sessions, _settings, _http, wording, **_):
        searched.append(wording)
        return SearchResult([answer] if wording == "how much for lunch" else [other])

    monkeypatch.setattr(tool, "search_documents", search)
    context = make_context()
    context.question = "how much for lunch"
    fake_live_actor(monkeypatch, context)
    result = await ask(context, "What does the meals guide say about cups?")
    assert searched == ["What does the meals guide say about cups?", context.question]
    assert mocks["ask"].await_count == 1
    assert "Nu. 250" in json.dumps(result)


async def test_a_short_document_is_given_as_a_whole(monkeypatch, found):
    first = section(
        "The fund plants trees.", headings=["Trees"], page_start=1, page_end=1
    )
    same = {"document_id": first.document_id, "version_id": first.version_id}
    goal = section(
        "One million by 2033.", headings=["Goal"], page_start=2, page_end=2, **same
    )
    help_ = section(
        "Sponsor a tree.", headings=["Help"], page_start=3, page_end=3, **same
    )
    # The search finds one section; the others come with it, in the document's order.
    found(
        sections=[goal],
        allowed=[first, goal, help_],
        lines="1.2, 2.2, 3.2",
        around=[first, goal, help_],
    )
    context = make_context()
    fake_live_actor(monkeypatch, context)
    (document,) = json.loads(await ask(context, "What is the fund?"))["documents"]
    assert document["whole_document"] == (
        "Trees\nThe fund plants trees.\n\nGoal\nOne million by 2033.\n\n"
        "Help\nSponsor a tree."
    )
    assert document["lines_that_answer"].count("\n\n") == 2
    assert "section" not in document
    reply = LiveReply(context.evidence, context, dict)
    reply.add("It plants trees.")
    assert reply.finish().endswith("**Source:** Meals guide, pages 1 to 3")


async def test_a_short_document_that_is_no_longer_allowed_stays_hidden(
    monkeypatch, found
):
    item = section()
    found(sections=[item], allowed=[], lines="1.1", around=[item])
    context = make_context()
    fake_live_actor(monkeypatch, context)
    assert await ask(context) == tool.MISSED


async def test_long_sections_are_given_while_they_fit(monkeypatch, found):
    items = [section(f"Rule {number}. " + "x" * 3990) for number in range(5)]
    found(sections=items, lines="1.2, 2.2, 3.2, 4.2, 5.2")
    context = make_context()
    fake_live_actor(monkeypatch, context)
    documents = json.loads(await ask(context))["documents"]
    # Every line that answers is given, with the text around it while there is room.
    assert len(documents) == len(context.evidence.passages) == 5
    assert sum("whole_section" in item for item in documents) == 3


async def test_a_heading_can_be_the_answer_together_with_its_text(monkeypatch, found):
    dzongkha = section("Mother tongue", headings=["Languages", "Dzongkha"])
    found(sections=[dzongkha], lines="1.1")
    context = make_context()
    fake_live_actor(monkeypatch, context)
    (document,) = json.loads(await ask(context))["documents"]
    assert document["lines_that_answer"] == "Languages > Dzongkha\n\nMother tongue"


async def test_sections_next_to_a_match_are_checked_too(monkeypatch, found):
    """A list is often spread over sections, and a search finds only some of them."""
    first = section("Ran a first aid course.", headings=["Areas", "Cedar"])
    same = {"document_id": first.document_id, "version_id": first.version_id}
    near = section("Ran a first aid visit.", headings=["Areas", "Gentian"], **same)
    other = section("Money for 2026.", headings=["Budget"], **same)
    # Too long to read as a whole.
    long = [
        section("y" * 3900, headings=["Annex", str(number)], **same)
        for number in range(6)
    ]
    every = [first, near, other, *long]
    mocks = found(sections=[first], allowed=every, lines="1.2, 2.2", around=every)
    context = make_context()
    fake_live_actor(monkeypatch, context)
    documents = json.loads(await ask(context, "Which areas ran first aid?"))[
        "documents"
    ]
    assert [item["section"] for item in documents] == [
        "Areas > Cedar",
        "Areas > Gentian",
    ]
    assert "Money for 2026" not in mocks["ask"].await_args.args[3]


async def test_contact_details_need_a_question_about_them(monkeypatch, found):
    text = "Dawa checks the tools. Write to dawa@example.test or call 17 000 101."
    found(sections=[section(text)], lines="1.1, 1.2")
    context = make_context()
    fake_live_actor(monkeypatch, context)
    hidden = await ask(context, "What does Dawa check?")
    assert "checks the tools" in hidden
    assert "dawa@" not in hidden and "17 000" not in hidden
    assert "dawa@" not in context.evidence.passages[0].text
    asked = await ask(context, "How can I contact Dawa?")
    assert "dawa@example.test" in asked and "17 000 101" in asked


async def test_a_follow_up_is_completed_before_the_search(monkeypatch, found):
    found(sections=[section()], lines="1.2")
    searched = []

    async def search(_sessions, _settings, _http, wording, **_):
        searched.append(wording)
        return SearchResult([section()])

    complete = AsyncMock(return_value="How much is the lunch allowance?")
    monkeypatch.setattr(tool, "search_documents", search)
    monkeypatch.setattr(tool, "complete_question", complete)
    context = make_context()
    context.question = "How much is it?"
    context.history = [ChatMessage(role="user", content="Is lunch paid?")]
    fake_live_actor(monkeypatch, context)
    await ask(context, "How much is it?")
    assert searched == ["How much is the lunch allowance?", "How much is it?"]
    # The model already wrote this one out.
    await ask(context, "What is the lunch allowance for volunteers?")
    assert complete.await_count == 1
