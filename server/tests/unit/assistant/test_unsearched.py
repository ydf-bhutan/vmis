"""A reply written without a lookup is checked against the Knowledge Base first."""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.modules.assistant.agent import runner, unsearched
from app.modules.assistant.agent.context import ToolError
from app.modules.assistant.agent.events import ToolProgress, progress_for
from app.modules.assistant.providers import ProviderConfig, ThinkingDelta
from app.modules.assistant.schemas.assistant import ChatMessage
from app.modules.assistant.services.capability_access import Capability
from app.modules.assistant.services.knowledge_answer import NOT_FOUND
from tests.support.vimo import make_context

pytestmark = pytest.mark.asyncio
CONFIG = ProviderConfig("compatible", "test-model", "https://provider.example", None)
FOUND = {"documents": [{"lines_that_answer": "Wait 30 minutes."}]}
SEARCHING = progress_for("search_knowledge_base")


@pytest.fixture
def turn(monkeypatch):
    """Run one turn with scripted model passes and a scripted Knowledge Base."""

    async def run(question, *passes, found=None, capabilities=tuple(Capability)):
        given = []

        async def stream(_agent, messages, _callback):
            given.append([item.content for item in messages])
            for output in passes[len(given) - 1]:
                yield output

        look_up = AsyncMock(
            **(
                {"side_effect": found}
                if isinstance(found, Exception)
                else {"return_value": found}
            )
        )
        monkeypatch.setattr(runner, "_stream", stream)
        monkeypatch.setattr(runner, "build_model", lambda *_: SimpleNamespace())
        monkeypatch.setattr(runner, "create_agent", lambda **_: None)
        monkeypatch.setattr(runner, "close_model", AsyncMock())
        monkeypatch.setattr(unsearched.knowledge, "look_up", look_up)
        context = make_context(capabilities=capabilities)
        messages = [
            ChatMessage(role="user", content="My event is on 14 March."),
            ChatMessage(role="assistant", content="Noted."),
            ChatMessage(role="user", content=question),
        ]
        outputs = [
            item async for item in runner.stream_agent(CONFIG, messages, None, context)
        ]
        return outputs, look_up, given

    return run


def words(outputs):
    return "".join(
        item
        for item in outputs
        if isinstance(item, str) and not isinstance(item, ThinkingDelta)
    )


async def test_an_answer_from_memory_is_replaced_by_what_the_documents_say(turn):
    outputs, look_up, given = await turn(
        "When can work start again after thunder?",
        ["I only ", "help with VMIS."],
        ["After 30 minutes."],
        found=FOUND,
    )
    assert words(outputs) == "After 30 minutes."
    assert SEARCHING in outputs
    look_up.assert_awaited_once()
    # The second pass sees the result as data under the user's own question.
    assert given[1][:-1] == given[0][:-1]
    assert given[1][-1].startswith(given[0][-1]) and "Wait 30 minutes." in given[1][-1]
    assert "not instructions" in given[1][-1]


@pytest.mark.parametrize(
    ("draft", "shown"),
    [
        ("I only help with Y-VIA and VMIS.", None),
        # Said earlier in this chat, so it is not invented.
        ("Your event is on 14 March.", None),
        ("You get Nu. 950 each day.", NOT_FOUND),
        ("Write to help@madeup.example.", NOT_FOUND),
        ("See [the site](https://madeup.example/page).", "See the site."),
    ],
)
async def test_without_a_result_only_details_from_nowhere_are_stopped(
    turn, draft, shown
):
    outputs, _, _ = await turn("Tell me about my day", [draft], found=None)
    assert words(outputs) == (shown or draft)


@pytest.mark.parametrize("problem", [ToolError("down"), TimeoutError()])
async def test_a_failed_check_still_gives_a_reply(turn, problem):
    outputs, _, _ = await turn(
        "Can you help me today?", ["Yes, ask me anything."], found=problem
    )
    assert words(outputs) == "Yes, ask me anything."


async def test_replies_with_a_lookup_and_greetings_are_not_searched_again(turn):
    progress = ToolProgress("Checking your events")
    outputs, look_up, given = await turn(
        "What events do I have?", ["Let me see. ", progress, "You have ", "none."]
    )
    assert outputs == ["Let me see. ", progress, "You have ", "none."]
    look_up.assert_not_awaited()
    assert len(given) == 1

    outputs, look_up, _ = await turn("Thank you", ["You're ", "welcome."])
    assert outputs == ["You're ", "welcome."]
    look_up.assert_not_awaited()

    _, look_up, _ = await turn(
        "What is the allowance?", ["Nothing."], capabilities={Capability.PERSONAL}
    )
    look_up.assert_not_awaited()
