"""Words written without a lookup stay hidden only until VMIS has searched."""

import asyncio

import pytest

from app.modules.assistant.agent import runner
from app.modules.assistant.agent.events import LookupsFinished, ToolProgress
from app.modules.assistant.providers import ProviderError
from app.modules.assistant.schemas.assistant import ChatMessage
from tests.support.vimo import make_context

pytestmark = pytest.mark.asyncio
QUESTION = [ChatMessage(role="user", content="When is my clean-up? I said 21 March.")]
FIRST = "Your clean-up is on 21 March. You told me so yourself earlier in this chat, and nothing "


@pytest.fixture
def turn(monkeypatch):
    """A model that writes until told to go on, and a search with a set result."""

    class Turn:
        go_on = asyncio.Event()
        found = asyncio.Event()
        result = None
        rest = ("has changed since. ", "Bring gloves.")
        stopped = False
        searches = 0

    async def stream(_agent, messages, _callback):
        if messages is not QUESTION:
            yield "The handbook says 21 March."
            return
        try:
            yield FIRST
            await Turn.go_on.wait()
            for item in Turn.rest:
                if isinstance(item, Exception):
                    raise item
                yield item
        except asyncio.CancelledError:
            Turn.stopped = True
            raise

    async def search(_context, _messages):
        Turn.searches += 1
        await Turn.found.wait()
        return Turn.result

    monkeypatch.setattr(runner, "_stream", stream)
    monkeypatch.setattr(runner, "with_knowledge", search)
    Turn.draft = lambda: runner._draft(None, make_context(), QUESTION, "", None)
    return Turn


async def collect(stream):
    return [item async for item in stream]


async def test_the_reply_goes_live_as_soon_as_the_search_has_nothing(turn):
    stream = turn.draft()
    assert isinstance(await anext(stream), ToolProgress)
    turn.found.set()
    assert await anext(stream) == LookupsFinished()
    # The model is still writing.
    assert await anext(stream) == "Your clean-up is on 21 March."
    turn.go_on.set()
    assert await collect(stream) == [
        " You told me so yourself earlier in this chat, and nothing has changed since.",
        " Bring gloves.",
    ]
    assert turn.searches == 1


async def test_an_answer_from_the_knowledge_base_replaces_the_hidden_words(turn):
    turn.result = [ChatMessage(role="user", content="With knowledge")]
    turn.found.set()
    items = await collect(turn.draft())
    assert [item for item in items if isinstance(item, str)] == [
        "The handbook says 21 March."
    ]
    # Nothing more is paid for once the words are not needed.
    assert turn.stopped


async def test_a_late_lookup_by_the_model_ends_the_search(turn):
    lookup = ToolProgress("Checking your events")
    turn.rest = (lookup, "You have one event.")
    turn.go_on.set()
    items = await asyncio.wait_for(collect(turn.draft()), 5)
    assert items[1:] == [FIRST, lookup, "You have one event."]


@pytest.mark.parametrize("searched", [True, False])
async def test_a_provider_failure_is_reported(turn, searched):
    turn.rest = (ProviderError("Provider unavailable"),)
    turn.go_on.set()
    if searched:
        turn.found.set()
    with pytest.raises(ProviderError):
        await asyncio.wait_for(collect(turn.draft()), 5)


async def test_closing_the_chat_stops_the_model_and_the_search(turn):
    stream = turn.draft()
    await anext(stream)
    await asyncio.sleep(0)
    waiting = asyncio.ensure_future(anext(stream))
    await asyncio.sleep(0.01)
    waiting.cancel()
    await asyncio.gather(waiting, return_exceptions=True)
    await stream.aclose()
    assert turn.stopped
    assert not [
        task for task in asyncio.all_tasks() if task is not asyncio.current_task()
    ]
