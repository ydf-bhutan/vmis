import copy
from types import SimpleNamespace

import pytest

from scripts.vimo_eval.metrics import (
    apply_groundedness_reviews,
    evidence_digest,
    score,
    tool_status,
)


def test_tool_scores_keep_selection_arguments_and_call_outcome_independent():
    case = {
        "expect": {"tool": "read_vmis_reports", "arguments": {"dataset": "activity"}}
    }
    calls = [
        {
            "id": "a",
            "name": "read_vmis_reports",
            "args": {"dataset": "activity", "check_unusual": False},
        },
        {
            "id": "b",
            "name": "read_vmis_reports",
            "args": {"dataset": "activity", "organization": "Outside"},
        },
        {"id": "c", "name": "search_knowledge_base", "args": {"question": "guide"}},
        {"id": "d", "name": "read_vmis_reports", "args": '{"dataset":'},
    ]
    capture = SimpleNamespace(
        model_tools=calls,
        generations=[None],
        tool_statuses={"a": "completed", "b": "denied", "c": "empty"},
    )
    graded = score(
        case, {"metrics": {"task_success": False}, "task_completed": True}, capture
    )
    assert graded == {
        "task_completion": {"passed": 1, "total": 1},
        "tool_selection": {"passed": 0, "total": 1},
        "tool_input_accuracy": {"passed": 1, "total": 3},
        "tool_call_success_rate": {"passed": 1, "total": 2},
    }


def test_recall_denominator_is_relevant_guides_and_excludes_empty_queries():
    capture = SimpleNamespace(model_tools=[], generations=[], tool_statuses={})
    result = {
        "guide_ids": ["a", "x", "y", "b"],
        "metrics": {"task_success": True, "guidance_retrieval": True},
    }
    assert score(
        {"expect": {"guide": "a", "relevant_guides": ["a", "b"]}}, result, capture
    )["recall_at_3"] == {"passed": 1, "total": 2}
    assert "recall_at_3" not in score({"expect": {"guide": None}}, result, capture)


def test_groundedness_binds_to_the_reviewed_answer_and_counts_extra_claims():
    row = {
        "id": "comparison",
        "attempt": 1,
        "answer": "Up from 1 to 3, which is double.",
        "grounding_evidence": [{"previous": 1, "current": 3}],
        "metrics": {},
    }
    reviews = [
        {
            "id": "comparison",
            "attempt": 1,
            "evidence_sha256": evidence_digest(row),
            "claims": [
                {"claim": "Up from 1 to 3", "supported": True},
                {"claim": "Double", "supported": False},
            ],
        }
    ]
    apply_groundedness_reviews([row], reviews)
    assert row["metrics"]["groundedness"] == {"passed": 1, "total": 2}
    changed = {**copy.deepcopy(row), "answer": "A new answer."}
    with pytest.raises(ValueError, match="evidence changed"):
        apply_groundedness_reviews([changed], reviews)


@pytest.mark.parametrize(
    ("content", "expected"),
    [
        ("Nothing in the Knowledge Base answers this. Say so.", "empty"),
        ("Report access is unavailable for this account.", "denied"),
        ("Reports are temporarily unavailable.", "error"),
    ],
)
def test_tool_outcome_classifies_application_responses(content, expected):
    assert tool_status(SimpleNamespace(content=content, status="success")) == expected
