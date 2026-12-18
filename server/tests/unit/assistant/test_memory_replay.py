import uuid
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

from app.modules.assistant.actions.schemas import ActionRead, ActionResult
from app.modules.assistant.services.capability_access import Capability
from app.modules.assistant.services.conversations import ReplayAccess
from app.modules.assistant.services.evidence import Evidence
from app.modules.assistant.services.memory import messages_for_model


@pytest.mark.parametrize("enabled", [True, False])
def test_guidance_transcript_access_is_independent_of_model_replay(enabled):
    turn = SimpleNamespace(
        id=uuid.uuid4(),
        position=1,
        prompt="How do I change my photo?",
        answer="Reviewed guide",
        evidence={"guides": {"guide": 1}},
    )
    access = ReplayAccess(
        False,
        set(),
        {"guide": 1},
        capabilities=frozenset({Capability.GUIDANCE}) if enabled else frozenset(),
    )
    evidence = Evidence()
    assert access.allows(turn.evidence)
    messages = messages_for_model("Follow up", [turn], access, evidence, None, 0)
    assert ("Reviewed guide" in [message.content for message in messages]) is enabled
    assert bool(evidence.guides) is enabled


@pytest.mark.parametrize(
    ("enabled", "scope", "recorded", "restored"),
    [
        (True, "school", "school", True),
        (False, "school", "school", False),
        (True, "different-school", "school", False),
        (True, None, None, False),
    ],
)
def test_report_followup_requires_capability_and_current_evidence_scope(
    enabled,
    scope,
    recorded,
    restored,
):
    turn = SimpleNamespace(
        id=uuid.uuid4(),
        position=1,
        prompt="Compare this month",
        answer="Previously generated report",
        evidence={
            "report_scope": recorded,
            "report_context": {"date_from": "2026-01-01", "date_to": "2026-01-31"},
        },
    )
    access = ReplayAccess(
        False,
        set(),
        {},
        report_scope=scope,
        capabilities=frozenset({Capability.REPORTING}) if enabled else frozenset(),
    )
    assert access.allows(turn.evidence) is (scope == recorded and bool(recorded))
    evidence = Evidence(reporting_enabled=True)
    messages = messages_for_model("And now?", [turn], access, evidence, None, 0)
    prompts = [message.content for message in messages]
    assert "Previously generated report" not in prompts
    assert ("Compare this month" in prompts) is restored
    assert (evidence.report_context is not None) is restored
    assert evidence.report_scope == (recorded if restored else None)


def test_action_outcomes_replay_from_server_records():
    turn = SimpleNamespace(
        id=uuid.uuid4(),
        position=1,
        prompt="Save the beach clean-up",
        answer="",
        evidence={},
    )
    action = ActionRead(
        id=uuid.uuid4(),
        kind="event.save",
        title="Save Beach clean-up",
        summary="The event will be added to your saved list.",
        confirm_label="Save event",
        details=[],
        status="completed",
        expires_at=datetime(2026, 12, 18, 12, tzinfo=UTC),
        result=ActionResult(message="Saved Beach clean-up."),
    )
    access = ReplayAccess(False, set(), {}, capabilities=frozenset())
    messages = messages_for_model(
        "Thanks", [turn], access, Evidence(), None, 0, {turn.id: [action]}
    )
    replies = [message.content for message in messages if message.role == "assistant"]
    assert replies == [
        "[Offered change 'Save Beach clean-up': completed (Saved Beach clean-up.)]"
    ]
