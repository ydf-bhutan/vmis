import asyncio
import uuid
from contextlib import asynccontextmanager, nullcontext
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from fastapi import HTTPException

from app.core.config import get_settings
from app.modules.assistant.agent.chat_models import build_model
from app.modules.assistant.providers import ProviderConfig
from app.modules.assistant.schemas.assistant import ConversationCompacted
from app.modules.assistant.services import context, conversations, memory
from app.modules.assistant.services.conversations import Compaction
from app.modules.assistant.services.runtime import MAX_BACKGROUND, AssistantRuntime


@pytest.fixture
def compaction(monkeypatch):
    chat = SimpleNamespace(
        id=uuid.uuid4(),
        owner_id=uuid.uuid4(),
        last_turn=14,
        summarized_through=0,
        summary=None,
    )
    state = SimpleNamespace(chat=chat, claim=uuid.uuid4(), counted=[], held=True)
    state.consume = AsyncMock()
    state.release = AsyncMock()
    state.claim_context = AsyncMock(return_value=(chat, state.claim))

    async def batch(_db, conversation):
        bound = min(conversation.summarized_through + 6, conversation.last_turn - 2)
        return list(range(conversation.summarized_through + 1, bound + 1))

    async def compact(_config, _client, summary, turns, *, timeout):
        assert 0 < timeout <= context.STEP_SECONDS
        return Compaction(f"{summary or ''}+{turns[-1]}", turns[-1])

    async def save(_db, _owner, _id, claim, step):
        assert claim == state.claim
        if state.held:
            chat.summary, chat.summarized_through = step.summary, step.through
        return state.held

    @asynccontextmanager
    async def slot(*_):
        yield

    @asynccontextmanager
    async def operation(*args):
        state.counted.append(args[3])
        yield

    state.compact = AsyncMock(side_effect=compact)
    monkeypatch.setattr(
        conversations, "owned_conversation", AsyncMock(return_value=chat)
    )
    monkeypatch.setattr(conversations, "claim_context", state.claim_context)
    monkeypatch.setattr(conversations, "save_compaction", save)
    monkeypatch.setattr(conversations, "release_context", state.release)
    monkeypatch.setattr(memory, "load_requested_batch", batch)
    monkeypatch.setattr(memory, "compact", state.compact)
    monkeypatch.setattr(
        context, "active_provider", AsyncMock(return_value=("config", 1))
    )
    monkeypatch.setattr(context, "consume_request", state.consume)
    monkeypatch.setattr(context.admission, "provider_slot", slot)
    monkeypatch.setattr(context, "admitted_operation", operation)
    monkeypatch.setattr(context, "budget_scope", lambda *_: nullcontext())
    state.run = lambda: context.compact_conversation(
        AsyncMock(),
        None,
        SimpleNamespace(redis=None, http=None),
        chat.owner_id,
        chat.id,
        uuid.uuid4(),
    )
    return state


@pytest.mark.asyncio
async def test_requested_compaction_covers_every_older_turn(compaction):
    assert await compaction.run() == ConversationCompacted(compacted=True)
    assert compaction.compact.await_count == 2
    assert (compaction.chat.summary, compaction.chat.summarized_through) == (
        "+6+12",
        12,
    )
    assert compaction.counted == ["chat_compaction"]
    assert compaction.release.await_args.args[3:] == (compaction.claim,)


@pytest.mark.asyncio
async def test_short_chat_uses_no_request(compaction):
    compaction.chat.last_turn = 2
    assert await compaction.run() == ConversationCompacted(compacted=False)
    compaction.consume.assert_not_awaited()
    compaction.compact.assert_not_awaited()


@pytest.mark.asyncio
async def test_busy_chat_costs_no_daily_request(compaction):
    compaction.claim_context.side_effect = HTTPException(409, "Wait")
    with pytest.raises(HTTPException) as error:
        await compaction.run()
    assert error.value.status_code == 409
    assert compaction.counted == []
    compaction.release.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", [None, HTTPException(429, "Budget reached")])
async def test_failed_compaction_releases_the_chat_unchanged(compaction, failure):
    compaction.compact.side_effect = failure
    compaction.compact.return_value = None
    with pytest.raises(HTTPException) as error:
        await compaction.run()
    assert error.value.status_code == (429 if failure else 503)
    assert compaction.chat.summarized_through == 0
    compaction.release.assert_awaited_once()


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", [None, HTTPException(429, "Budget reached")])
async def test_later_failure_keeps_earlier_progress(compaction, failure):
    compaction.compact.side_effect = [Compaction("First", 6), failure]
    assert await compaction.run() == ConversationCompacted(
        compacted=True, remaining=True
    )
    assert compaction.chat.summarized_through == 6


@pytest.mark.asyncio
async def test_total_time_is_bounded(compaction, monkeypatch):
    times = iter([0, 1, context.TOTAL_SECONDS])
    monkeypatch.setattr(context, "time", SimpleNamespace(monotonic=lambda: next(times)))
    assert (await compaction.run()).remaining
    assert compaction.compact.await_count == 1


@pytest.mark.asyncio
async def test_lost_claim_reports_that_nothing_was_saved(compaction):
    compaction.held = False
    with pytest.raises(HTTPException) as error:
        await compaction.run()
    assert error.value.status_code == 503


@pytest.mark.asyncio
async def test_leaving_cancels_the_work_and_frees_the_chat(compaction):
    started = asyncio.Event()

    async def hang(*_, **__):
        started.set()
        await asyncio.Event().wait()

    async def disconnected():
        return started.is_set()

    compaction.compact.side_effect = hang
    with pytest.raises(HTTPException) as error:
        await asyncio.wait_for(
            context.while_connected(
                SimpleNamespace(is_disconnected=disconnected), compaction.run()
            ),
            5,
        )
    assert error.value.status_code == 499
    compaction.release.assert_awaited_once()


def turn(position, evidence=None, answer="Answer"):
    return SimpleNamespace(
        position=position,
        prompt=f"Question {position}",
        answer=f"{answer} {position}" if answer else None,
        evidence=evidence,
    )


@pytest.mark.asyncio
async def test_summary_keeps_guide_questions_without_restricted_answers(monkeypatch):
    model = SimpleNamespace(
        ainvoke=AsyncMock(return_value=SimpleNamespace(text="é" * 5000))
    )
    monkeypatch.setattr(memory, "build_model", lambda *_: model)
    result = await memory.compact(
        ProviderConfig("ollama", "qwen3.5:4b", "http://localhost:11434", None),
        None,
        None,
        [
            turn(1),
            turn(2, {"guides": {"guide": 1}}),
            turn(3, {"report_scope": "scope"}),
            turn(4, {"guides": {"guide": 1}, "managed_events": ["event"]}),
            turn(5, answer=None),
            turn(6, {"documents": {"document": "version"}}),
        ],
    )
    sent = model.ainvoke.await_args.args[0][1].content
    assert "Answer 1" in sent and "Question 2" in sent
    assert "Question 6" in sent and "Answer 6" not in sent
    assert not any(
        text in sent for text in ("Answer 2", "Question 3", "Question 4", "Question 5")
    )
    # An overlong summary is shortened instead of failing the whole request.
    assert result.through == 6
    assert len(result.summary.encode()) <= memory.SUMMARY_BYTES


@pytest.mark.asyncio
async def test_summary_does_not_spend_its_output_on_thinking(monkeypatch):
    seen = []

    async def invoke(model, *_args, **_kwargs):
        seen.append(model.reasoning)
        return SimpleNamespace(text="Summary")

    config = ProviderConfig("ollama", "qwen3.5:4b", "http://localhost:11434", None)
    async with httpx.AsyncClient() as client:
        chat_model = build_model(config, client)
        assert chat_model.reasoning is True
        monkeypatch.setattr(type(chat_model), "ainvoke", invoke)
        monkeypatch.setattr(memory, "build_model", lambda *_: chat_model)
        assert await memory.compact(config, client, None, [turn(1)])
    assert seen == [False]


@pytest.mark.parametrize(
    ("sizes", "expected"),
    [
        # Newest first. Short chats stay as they are.
        ([(3, 500), (2, 500), (1, 500)], None),
        # Many short turns: the turn limit applies and the newest eight are kept.
        ([(position, 100) for position in range(21, 0, -1)], 13),
        # Long replies: the size limit applies long before the turn limit.
        ([(position, 2_500) for position in range(7, 0, -1)], 5),
        # The latest two are always kept, however long they are.
        ([(3, 8_000), (2, 8_000), (1, 8_000)], 1),
        ([(2, 8_000), (1, 9_000)], None),
    ],
)
def test_only_a_chat_that_outgrew_its_room_is_summarized(sizes, expected):
    assert memory.last_to_summarize(sizes, memory.AFTER_REPLY) == expected


@pytest.mark.asyncio
async def test_background_work_is_limited_and_stops_with_the_server():
    runtime = AssistantRuntime(get_settings())
    stopped = []

    async def hang(number):
        try:
            await asyncio.Event().wait()
        finally:
            stopped.append(number)

    for number in range(MAX_BACKGROUND):
        assert runtime.has_room
        runtime.run_in_background(hang(number))
    assert not runtime.has_room
    await asyncio.sleep(0)
    await runtime.close()
    assert sorted(stopped) == list(range(MAX_BACKGROUND))
    assert runtime.has_room
