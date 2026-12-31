"""Feedback and registration changes, and reading one announcement."""

import uuid
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException

from app.modules.assistant.actions import service as action_service
from app.modules.assistant.actions.base import ActionActor, ActionRejected
from app.modules.assistant.actions.handlers import feedback, registration
from app.modules.assistant.actions.registry import HANDLERS
from app.modules.assistant.agent.context import ToolError
from app.modules.assistant.tools import inbox
from app.modules.assistant.tools.registry import build_tools
from app.modules.events.schemas import EventFeedbackQuestion
from app.modules.reports.services.assistant_activity import change_in_words
from tests.support.vimo import fake_live_actor, make_context

RATING, CHOICES, YES_NO, TEXT = (uuid.uuid4() for _ in range(4))
QUESTIONS = [
    EventFeedbackQuestion(id=RATING, prompt="Overall", response_type="RATING"),
    EventFeedbackQuestion(
        id=CHOICES,
        prompt="What did you enjoy?",
        response_type="MULTIPLE_CHOICE",
        options=["People", "Place"],
        required=False,
    ),
    EventFeedbackQuestion(
        id=YES_NO, prompt="Join again?", response_type="YES_NO", required=False
    ),
    EventFeedbackQuestion(id=TEXT, prompt="Suggestions", required=False),
]
PROMPTS = {question.id: question.prompt for question in QUESTIONS}
ACTOR = ActionActor(uuid.uuid4(), frozenset({"registrations.create"}))
HANDLER = HANDLERS["event.submit_feedback"]


def attended(**changes):
    return SimpleNamespace(
        **{
            "title": "Tree planting",
            "status": "COMPLETED",
            "current_user_registration_status": "REGISTERED",
            "current_user_attendance_status": "PRESENT",
            "current_user_attendance_review_required": False,
            "current_user_feedback": None,
            "feedback_questions": QUESTIONS,
        }
        | changes
    )


def arguments(*answers, comment=None):
    return HANDLER.arguments.model_validate(
        {
            "event_id": uuid.uuid4(),
            "answers": [
                {"question": PROMPTS.get(q, "Unknown"), "values": v} for q, v in answers
            ],
            "comment": comment,
        }
    )


@pytest.fixture
def event(monkeypatch):
    def use(value):
        monkeypatch.setattr(
            feedback.opportunities,
            "volunteer_event_detail",
            AsyncMock(return_value=value),
        )

    use(attended())
    return use


@pytest.mark.asyncio
async def test_feedback_card_shows_every_answer_in_words(event):
    preview = await HANDLER.prepare(
        None,
        ACTOR,
        arguments(
            (RATING, ["4"]),
            (CHOICES, ["People", "Place"]),
            (YES_NO, ["Yes"]),
            (TEXT, ["More shade"]),
            comment="Thank you",
        ),
    )
    assert preview.details == [
        ("Overall", "4 out of 5"),
        ("What did you enjoy?", "People, Place"),
        ("Join again?", "Yes"),
        ("Suggestions", "More shade"),
        ("Additional comments", "Thank you"),
    ]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "answers",
    [
        [(RATING, ["9"])],
        [(RATING, ["great"])],
        [(RATING, ["4"]), (CHOICES, ["Food"])],
        [(RATING, ["4"]), (YES_NO, ["maybe"])],
        [(TEXT, ["No rating given"])],
    ],
)
async def test_feedback_rejects_answers_the_form_would_reject(event, answers):
    with pytest.raises(HTTPException) as error:
        await HANDLER.prepare(None, ACTOR, arguments(*answers))
    assert error.value.status_code == 422


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "answers",
    [
        [(uuid.uuid4(), ["4"])],
        [(RATING, ["4"]), (RATING, ["5"])],
        [(RATING, ["4", "5"])],
    ],
)
async def test_feedback_rejects_unknown_repeated_or_ambiguous_answers(event, answers):
    with pytest.raises(ActionRejected):
        await HANDLER.prepare(None, ACTOR, arguments(*answers))


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "changes",
    [
        {"status": "OPEN"},
        {"current_user_attendance_status": "ABSENT"},
        {"current_user_attendance_review_required": True},
        {"current_user_registration_status": None},
        {"current_user_feedback": object()},
    ],
)
async def test_feedback_is_offered_only_when_the_form_is_open(event, changes):
    event(attended(**changes))
    with pytest.raises(ActionRejected):
        await HANDLER.prepare(None, ACTOR, arguments((RATING, ["4"])))


@pytest.mark.asyncio
async def test_confirmed_feedback_stops_when_a_question_was_reworded(
    event, monkeypatch
):
    submit = AsyncMock()
    monkeypatch.setattr(feedback.event_feedback, "submit_event_feedback", submit)
    data = arguments((RATING, ["4"]))
    reworded = QUESTIONS[0].model_copy(update={"prompt": "How safe was it?"})
    event(attended(feedback_questions=[reworded]))
    with pytest.raises(HTTPException, match="questions changed") as error:
        await HANDLER.execute(None, ACTOR, data, None)
    assert error.value.status_code == 409
    submit.assert_not_awaited()


@pytest.mark.asyncio
async def test_feedback_uses_the_event_page_when_a_question_repeats(event):
    twin = QUESTIONS[0].model_copy(update={"id": uuid.uuid4()})
    event(attended(feedback_questions=[QUESTIONS[0], twin]))
    with pytest.raises(ActionRejected, match="event page"):
        await HANDLER.prepare(None, ACTOR, arguments((RATING, ["4"])))


@pytest.mark.asyncio
async def test_confirmed_feedback_uses_the_event_service(event, monkeypatch):
    submit = AsyncMock()
    monkeypatch.setattr(feedback.event_feedback, "submit_event_feedback", submit)
    db = SimpleNamespace(rollback=AsyncMock())
    data = arguments((RATING, ["4"]), (YES_NO, ["no"]), comment="Thanks")
    await HANDLER.execute(db, ACTOR, data, None)
    _, event_id, payload, user_id = submit.await_args.args
    assert (event_id, user_id) == (data.event_id, ACTOR.user_id)
    assert payload.custom_answers == {str(RATING): 4, str(YES_NO): False}
    assert payload.content == "Thanks"
    db.rollback.assert_awaited_once()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("kind", "service", "reopen"),
    [
        ("event.close_registration", "close_event_registration", False),
        ("event.reopen_registration", "reopen_event_registration", True),
    ],
)
async def test_registration_changes_preview_then_use_the_event_service(
    monkeypatch, kind, service, reopen
):
    check = AsyncMock(
        return_value=(
            SimpleNamespace(title="Clean-up", timezone_name="Asia/Thimphu"),
            datetime(2027, 1, 9, 6, tzinfo=UTC),
        )
    )
    change = AsyncMock()
    monkeypatch.setattr(
        registration.event_lifecycle, "check_registration_change", check
    )
    monkeypatch.setattr(registration.event_lifecycle, service, change)
    handler = HANDLERS[kind]
    data = handler.arguments.model_validate({"event_id": uuid.uuid4()})
    preview = await handler.prepare("db", ACTOR, data)
    assert check.await_args.kwargs == {"reopen": reopen}
    assert preview.details[1][1] == "Sat 09 Jan 2027, 12:00 (Asia/Thimphu)"
    change.assert_not_awaited()
    await handler.execute("db", ACTOR, data, None)
    change.assert_awaited_once_with("db", data.event_id, ACTOR.user_id)


@pytest.mark.asyncio
async def test_staff_change_is_refused_when_coordination_is_paused(monkeypatch):
    handler = HANDLERS["event.close_registration"]
    context = make_context(permissions={"events.update"}, turn=True)
    fake_live_actor(monkeypatch, context, {"events.update"})
    monkeypatch.setattr(
        action_service, "capability_available", AsyncMock(return_value=False)
    )
    with pytest.raises(ToolError, match="unavailable"):
        await action_service.propose(
            context, handler, handler.arguments.model_validate({"event_id": RATING})
        )


@pytest.mark.asyncio
@pytest.mark.parametrize("reader", [True, False])
async def test_announcement_text_is_only_for_its_audience(monkeypatch, reader):
    # Managing announcements does not make every announcement the user's own.
    context = make_context(permissions={"announcements.read"})
    fake_live_actor(monkeypatch, context, {"announcements.read"})
    row = SimpleNamespace(
        id=uuid.uuid4(),
        title="Camp moved",
        content="<p>The camp is now in <strong>Paro</strong>.</p>",
        published_at=datetime(2027, 1, 1, tzinfo=UTC),
        attachments=[],
    )
    monkeypatch.setattr(inbox, "retrieve", AsyncMock(return_value=row))
    monkeypatch.setattr(inbox, "in_audience", AsyncMock(return_value=reader))
    monkeypatch.setattr(inbox, "FileService", lambda *_: None)
    tool = next(t for t in build_tools(context) if t.name == "read_announcement")
    result = await tool.ainvoke({"announcement_id": str(row.id)})
    assert ("The camp is now in Paro" in result) is reader
    assert ("unavailable to this account" in result) is not reader


def test_comparison_states_its_direction():
    words = change_in_words({"registrations": -2, "total_events": 0, "attended": 3})
    assert words["registrations"] == "2 lower in window than in compare_with"
    assert words["total_events"] == "no change from compare_with"
    assert words["attended"].startswith("3 higher in window")
