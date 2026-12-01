import json
import uuid
from contextlib import nullcontext
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import httpx
import pytest
from fastapi import HTTPException

from app.modules.assistant.providers import ProviderConfig
from app.modules.onboarding.services.common import WorkflowActor
from app.modules.volunteer_shortlists import agent
from app.modules.volunteer_shortlists.intent import (
    CriteriaDraft,
    IntentRequest,
    ProposedIntent,
    interpret,
    resolve_proposal,
)
from app.modules.volunteer_shortlists.schemas import SelectionCriteria

PERMISSIONS = frozenset({"skills.read", "hours.read", "volunteers.read_all"})
CODING = uuid.UUID(int=1)
FIRST_AID = uuid.UUID(int=2)
PROVIDER = ProviderConfig("compatible", "test-model", "https://model.example/v1", None)
pytestmark = pytest.mark.asyncio


@pytest.fixture(autouse=True)
def stub_provider_admission(monkeypatch):
    monkeypatch.setattr(agent.admission, "provider_slot", lambda *_: nullcontext())


def catalog(*skills):
    db = AsyncMock()
    db.execute.return_value = Mock(all=Mock(return_value=skills))
    return db


def context(db, client):
    return agent.Context(
        db,
        WorkflowActor(uuid.uuid4(), PERMISSIONS, frozenset(), True),
        "volunteer",
        None,
        SimpleNamespace(http=client, redis=None),
    )


def model_response(proposal):
    payload = {
        "choices": [
            {"delta": {"content": json.dumps(proposal)}, "finish_reason": "stop"}
        ]
    }
    return httpx.Response(200, content=f"data: {json.dumps(payload)}\n\n")


async def test_free_form_request_uses_model_proposal_to_resolve_real_catalog_and_hours(
    monkeypatch,
):
    prompt = "Give me a trio of folks who can write software and have put in twenty hours or more."
    db = catalog((CODING, "Coding"))
    monkeypatch.setattr(
        agent, "active_provider", AsyncMock(return_value=(PROVIDER, None))
    )
    monkeypatch.setattr(
        agent.selection,
        "criteria_labels",
        AsyncMock(return_value={"skill_id": "Coding", "min_hours": "20"}),
    )
    prior = CriteriaDraft(
        criteria=SelectionCriteria(skill_id=FIRST_AID), method="draw", capacity=1
    )

    def handle(request):
        wire = request.content.decode()
        assert prompt in wire
        assert "Technical workshop" in wire
        assert "Help participants build their first app" in wire
        assert str(FIRST_AID) not in wire
        assert str(CODING) not in wire
        return model_response(
            {
                "outcome": "match",
                "action": "replace",
                "skills": ["Coding"],
                "min_hours": "20",
                "capacity": 3,
            }
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
        result = (
            await agent.graph.ainvoke(
                {
                    "request": IntentRequest(request=prompt, conversational=True),
                    "prior": prior,
                },
                context=replace(
                    context(db, client),
                    shortlist_name="Technical workshop",
                    shortlist_purpose="Help participants build their first app",
                ),
            )
        )["result"]

    assert result.outcome == "match"
    assert (result.skill_id, result.min_hours, result.method, result.capacity) == (
        CODING,
        "20",
        "ranked",
        3,
    )
    assert result.review_requested
    assert "coding" in str(db.execute.call_args.args[0].compile().params)


@pytest.mark.parametrize(
    "text",
    [
        "Find volunteers named Dorji",
        "Find volunteers born on 2000-02-02",
        "Find volunteers with phone 17123456",
        "Find volunteers with email someone@example.org",
        "Pick the person with passport XY123456",
        "Use +975 17 12 34 56",
    ],
)
async def test_common_personal_identifiers_never_reach_provider(monkeypatch, text):
    active_provider = AsyncMock()
    monkeypatch.setattr(agent, "active_provider", active_provider)
    result = (
        await agent.graph.ainvoke(
            {"request": IntentRequest(request=text)}, context=context(catalog(), None)
        )
    )["result"]
    assert result.outcome == "unsupported"
    active_provider.assert_not_awaited()


async def test_screenshot_followups_keep_hours_and_route_account_questions(monkeypatch):
    provider = AsyncMock()
    monkeypatch.setattr(agent, "active_provider", provider)

    async def labels(_db, _actor, criteria):
        return {
            key: str(value)
            for key, value in criteria.model_dump(
                mode="json", exclude_none=True
            ).items()
        }

    monkeypatch.setattr(agent.selection, "criteria_labels", labels)
    prior = CriteriaDraft(criteria=SelectionCriteria(min_hours=10))
    for prompt in (
        "can you also add gender. Only select males",
        "select best 2",
        "proceed.",
    ):
        result = (
            await agent.graph.ainvoke(
                {
                    "request": IntentRequest(request=prompt, conversational=True),
                    "prior": prior,
                },
                context=context(catalog(), None),
            )
        )["result"]
        assert result.outcome == "match"
        assert result.min_hours == "10"
        assert result.additional_criteria == {"gender": "MALE"}
        prior = CriteriaDraft(
            criteria=SelectionCriteria(
                min_hours=result.min_hours, **result.additional_criteria
            ),
            method=result.method,
            capacity=result.capacity,
            ranking=result.ranking,
        )
    assert result.review_requested and prior.method == "ranked" and prior.capacity == 2
    result = (
        await agent.graph.ainvoke(
            {
                "request": IntentRequest(
                    request="how can i change my password", conversational=True
                ),
                "prior": prior,
            },
            context=context(catalog(), None),
        )
    )["result"]
    assert result.outcome == "general"
    provider.assert_not_awaited()


async def test_hours_followup_acknowledges_the_change_without_repeating_selection_method(
    monkeypatch,
):
    organization = uuid.uuid4()
    monkeypatch.setattr(
        agent, "active_provider", AsyncMock(return_value=(PROVIDER, None))
    )
    monkeypatch.setattr(
        agent,
        "interpret",
        AsyncMock(return_value=ProposedIntent(outcome="match", min_hours="20")),
    )
    monkeypatch.setattr(
        agent.selection,
        "criteria_labels",
        AsyncMock(
            return_value={
                "min_hours": "20",
                "organization_id": "Gyalpozhing College of Information Technology",
            }
        ),
    )
    result = (
        await agent.graph.ainvoke(
            {
                "request": IntentRequest(
                    request="they should have atleast 20 hiurs", conversational=True
                ),
                "prior": CriteriaDraft(
                    criteria=SelectionCriteria(organization_id=organization),
                    method="all",
                ),
            },
            context=context(catalog(), None),
        )
    )["result"]
    assert result.reply == "I'll look for volunteers with at least 20 verified hours."
    assert result.additional_criteria == {"organization_id": str(organization)}
    assert result.method == "all"


async def test_missing_selection_method_explains_both_available_choices(monkeypatch):
    monkeypatch.setattr(
        agent, "active_provider", AsyncMock(return_value=(PROVIDER, None))
    )
    monkeypatch.setattr(
        agent,
        "interpret",
        AsyncMock(return_value=ProposedIntent(outcome="match", min_hours="20")),
    )
    monkeypatch.setattr(
        agent.selection, "criteria_labels", AsyncMock(return_value={"min_hours": "20"})
    )
    result = (
        await agent.graph.ainvoke(
            {
                "request": IntentRequest(
                    request="at least 20 hours", conversational=True
                )
            },
            context=context(catalog(), None),
        )
    )["result"]
    assert result.needs_input
    assert result.question == (
        "Would you like to include everyone who matches, or rank volunteers for a limited "
        "number of places? You can also tell me how many you need."
    )
    assert result.reply.endswith(result.question)


@pytest.mark.parametrize(
    "prompt",
    [
        "i want 2 volunteers. and then 3 waitlist",
        "can select 2 and have 3 waitlist",
        "Yes. 2 volunteers and 3 alternative",
        "Pick two volunteers and three alternates",
    ],
)
async def test_waitlist_followups_preserve_institution_without_inference(
    monkeypatch, prompt
):
    provider = AsyncMock()
    monkeypatch.setattr(agent, "active_provider", provider)
    organization = uuid.uuid4()
    monkeypatch.setattr(
        agent.selection,
        "criteria_labels",
        AsyncMock(
            return_value={
                "organization_id": "Gyalpozhing College of Information Technology"
            }
        ),
    )
    prior = CriteriaDraft(criteria=SelectionCriteria(organization_id=organization))
    ctx = context(catalog(), None)
    for text, expected in (("what is the difference", "inform"), (prompt, "match")):
        result = (
            await agent.graph.ainvoke(
                {
                    "request": IntentRequest(request=text, conversational=True),
                    "prior": prior,
                },
                context=ctx,
            )
        )["result"]
        assert result.outcome == expected
    assert (result.capacity, result.waitlist_capacity) == (2, 3)
    assert result.additional_criteria == {"organization_id": str(organization)}
    assert result.review_requested
    assert result.ranking == ["verified_hours"]
    provider.assert_not_awaited()


@pytest.mark.parametrize(
    ("proposal", "unresolved", "outcome", "skill", "review"),
    [
        ({"min_hours": "30"}, False, "match", FIRST_AID, False),
        ({"min_hours": "30", "method": "draw"}, False, "match", FIRST_AID, False),
        ({"remove": ["skill_id"]}, False, "match", None, False),
        ({"action": "review"}, False, "match", FIRST_AID, True),
        ({"action": "review"}, True, "clarify", None, False),
        ({"action": "clear"}, False, "match", None, False),
        ({"outcome": "unsupported", "capacity": 3}, False, "unsupported", None, False),
    ],
)
async def test_follow_up_applies_only_proposed_changes(
    monkeypatch, proposal, unresolved, outcome, skill, review
):
    monkeypatch.setattr(
        agent, "active_provider", AsyncMock(return_value=(PROVIDER, None))
    )
    monkeypatch.setattr(
        agent,
        "interpret",
        AsyncMock(
            return_value=ProposedIntent.model_validate({"outcome": "match", **proposal})
        ),
    )

    async def labels(_db, _actor, criteria):
        return {
            key: "First Aid" if key == "skill_id" else str(value)
            for key, value in criteria.model_dump(exclude_none=True).items()
        }

    monkeypatch.setattr(agent.selection, "criteria_labels", labels)
    prior = CriteriaDraft(
        criteria=SelectionCriteria(skill_id=FIRST_AID, min_hours=20),
        method="draw",
        capacity=3,
    )
    result = (
        await agent.graph.ainvoke(
            {
                "request": IntentRequest(
                    request="Make that change",
                    conversational=True,
                    unresolved_followup=unresolved,
                ),
                "prior": prior,
            },
            context=context(catalog(), None),
        )
    )["result"]
    assert (result.outcome, result.skill_id, result.review_requested) == (
        outcome,
        skill,
        review,
    )
    if outcome == "match":
        assert result.capacity == 3
        assert result.min_hours == (
            None
            if proposal.get("action") == "clear"
            else proposal.get("min_hours", "20")
        )


@pytest.mark.parametrize(
    ("text", "expected_ages", "expected_hours"),
    [
        ("Select volunteers aged 23 to 35.", {"min_age": "23", "max_age": "35"}, None),
        ("Select volunteers, excluding those aged 23 to 35.", {}, None),
        ("Select volunteers who mentor students aged 23 to 35.", {}, None),
        ("Draw volunteers with 12.5 verified hours.", {}, "12.5"),
        ("Draw volunteers with 12.5 verified hours or more.", {}, None),
    ],
)
async def test_explicit_numeric_criteria_are_checked_when_the_model_omits_them(
    text, expected_ages, expected_hours
):
    result = await resolve_proposal(
        catalog(),
        IntentRequest(request=text),
        ProposedIntent(outcome="match"),
        "volunteer",
        PERMISSIONS,
        None,
    )
    assert result.additional_criteria == expected_ages
    assert result.hours_to_clarify == expected_hours
    assert result.outcome == ("clarify" if expected_hours else "match")


@pytest.mark.parametrize(
    ("text", "expected_hours"),
    [
        ("Choose tutors with no more than 8.5 verified hours.", "8.5"),
        ("Do not require a maximum of 8.5 verified hours.", None),
    ],
)
async def test_explicit_decimal_maximum_is_preserved(text, expected_hours):
    result = await resolve_proposal(
        catalog(),
        IntentRequest(request=text),
        ProposedIntent(outcome="match"),
        "volunteer",
        PERMISSIONS,
        None,
    )
    assert result.max_hours == expected_hours


async def test_unqualified_hours_clarify_even_if_model_assumes_a_bound():
    intent = await resolve_proposal(
        catalog(),
        IntentRequest(request="Pick two volunteers with 18 verified hours."),
        ProposedIntent(outcome="match", min_hours="18.0", method="ranked", capacity=2),
        "volunteer",
        PERMISSIONS,
        None,
    )
    assert (intent.outcome, intent.hours_to_clarify) == ("clarify", "18")


@pytest.mark.parametrize(
    ("text", "expected_outcome", "expected_method"),
    [
        ("Include all matching volunteers.", "match", "all"),
        ("Select everyone using a random draw.", "clarify", None),
        ("Do not select everyone.", "match", "ranked"),
    ],
)
async def test_select_all_uses_explicit_request_with_conflict_guard(
    text, expected_outcome, expected_method
):
    result = await resolve_proposal(
        catalog(),
        IntentRequest(request=text),
        ProposedIntent(outcome="match", method="draw", capacity=2),
        "volunteer",
        PERMISSIONS,
        None,
    )
    assert (result.outcome, result.method) == (expected_outcome, expected_method)
    if result.method == "all":
        assert result.capacity is None


async def test_ambiguous_skill_then_hours_keeps_other_criteria():
    db = catalog((CODING, "Coding"), (FIRST_AID, "First Aid"))
    request = IntentRequest(
        request="Draw four people with coding or first aid and 25 hours"
    )
    proposed = ProposedIntent(
        outcome="match",
        skills=["Coding", "First Aid"],
        ambiguous_hours="25",
        capacity=4,
    )
    first = await resolve_proposal(
        db, request, proposed, "volunteer", PERMISSIONS, None
    )
    assert [option.id for option in first.skill_options] == [CODING, FIRST_AID]
    second = await resolve_proposal(
        db,
        request.model_copy(update={"skill_choice": CODING}),
        proposed,
        "volunteer",
        PERMISSIONS,
        None,
    )
    assert second.hours_to_clarify == "25"
    resolved = await resolve_proposal(
        db,
        request.model_copy(update={"skill_choice": CODING, "hours_bound": "minimum"}),
        proposed,
        "volunteer",
        PERMISSIONS,
        None,
    )
    assert (resolved.skill_id, resolved.min_hours, resolved.capacity) == (
        CODING,
        "25",
        4,
    )


@pytest.mark.parametrize(
    "fields", [{"skills": ["Coding"]}, {"min_hours": "20"}, {"ambiguous_hours": "20"}]
)
async def test_model_proposal_cannot_bypass_filter_permissions(fields):
    db = catalog()
    with pytest.raises(HTTPException) as error:
        await resolve_proposal(
            db,
            IntentRequest(request="Use these filters"),
            ProposedIntent(outcome="match", **fields),
            "volunteer",
            frozenset(),
            None,
        )
    assert error.value.status_code == 403
    db.execute.assert_not_awaited()


@pytest.mark.parametrize(
    "proposal",
    [
        {"outcome": "match", "skill_id": str(CODING)},
        {"outcome": "match", "remove": ["anything"]},
        {"outcome": "match", "capacity": 5001},
        {"outcome": "match", "min_hours": "-20"},
    ],
)
async def test_invalid_model_output_cannot_become_a_draft(proposal):
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda _: model_response(proposal))
    ) as client:
        with pytest.raises(HTTPException) as error:
            await interpret(PROVIDER, client, "Pick a trio", "volunteer", None)
    assert error.value.status_code == 503


@pytest.mark.parametrize("provider", ["ollama", "openai"])
async def test_other_provider_adapters_accept_structured_proposal(provider):
    proposal = json.dumps({"outcome": "match", "min_hours": "20.00", "capacity": 3})

    def handle(request):
        if provider == "ollama":
            assert request.url.path == "/api/chat"
            assert json.loads(request.content)["format"]["type"] == "object"
            events = [
                {"message": {"thinking": "Thinking"}},
                {"message": {"content": proposal}},
                {"done": True},
            ]
            wire = "".join(json.dumps(event) + "\n" for event in events)
        else:
            events = [
                {"type": "response.output_text.delta", "delta": proposal},
                {"type": "response.completed"},
            ]
            wire = "".join(f"data: {json.dumps(event)}\n\n" for event in events)
        return httpx.Response(200, content=wire)

    url = (
        "http://127.0.0.1:11434" if provider == "ollama" else "https://model.example/v1"
    )
    async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
        result = await interpret(
            ProviderConfig(provider, "test-model", url, None),
            client,
            "Pick a trio",
            "volunteer",
            None,
        )
    assert (result.outcome, result.min_hours, result.capacity) == ("match", "20.00", 3)
