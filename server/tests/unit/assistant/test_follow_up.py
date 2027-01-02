"""A follow-up is written out before it is searched, and never blocks the search."""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException

from app.modules.assistant.schemas.assistant import ChatMessage
from app.modules.assistant.services import follow_up, knowledge_evidence
from tests.support.vimo import make_context

pytestmark = pytest.mark.asyncio
CHAT = [
    ChatMessage(role="user", content="Tell me about the Spring Watch project."),
    ChatMessage(role="assistant", content="It mapped springs with volunteers."),
]


@pytest.fixture
def model(monkeypatch):
    invoke = AsyncMock()
    fake = SimpleNamespace(ainvoke=invoke)
    for module in (follow_up, knowledge_evidence):
        monkeypatch.setattr(module, "build_model", lambda *_: fake)
        monkeypatch.setattr(module, "close_model", AsyncMock())
    return invoke


async def complete(question="How many did it map?", history=CHAT):
    context = make_context()
    return await follow_up.complete_question(
        context.config, context.http, history, question, 300
    )


async def test_references_are_filled_in(model):
    model.return_value = SimpleNamespace(
        text='"How many springs did Spring Watch map?"\n'
    )
    assert await complete() == "How many springs did Spring Watch map?"
    assert "Spring Watch project" in model.await_args.args[0][1].content
    # Nothing to refer to, so no model call.
    model.reset_mock()
    assert await complete(history=[]) == "How many did it map?"
    model.assert_not_awaited()


@pytest.mark.parametrize("reply", ["", "x" * 301, RuntimeError("down"), TimeoutError()])
async def test_the_question_itself_is_used_when_that_fails(model, reply):
    if isinstance(reply, Exception):
        model.side_effect = reply
    else:
        model.return_value = SimpleNamespace(text=reply)
    assert await complete() == "How many did it map?"


async def test_a_spent_budget_is_reported(model):
    model.side_effect = HTTPException(402, "spent")
    with pytest.raises(HTTPException):
        await complete()


async def test_an_empty_evidence_reply_is_not_an_answer(model):
    """A model that used all its room for thinking has not said NONE."""
    model.return_value = SimpleNamespace(text=" ")
    context = make_context()
    with pytest.raises(ValueError):
        await knowledge_evidence.choose_lines(
            context.config,
            context.http,
            "Is lunch paid?",
            [knowledge_evidence.Source("Meals", "Lunch is paid.")],
        )
