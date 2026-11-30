import pytest

from scripts.ai_eval.ground_truth import DATA, EXPECTED_FEATURES, validate
from scripts.ai_eval.metrics import load_jsonl, retrieval_metrics, score_record


def test_ca4_dataset_is_complete_source_reviewed_and_synthetic():
    result = validate(load_jsonl(DATA / "scenarios.jsonl"))

    assert result["valid"] is True
    assert result["scenario_count"] == 100
    assert result["feature_counts"] == EXPECTED_FEATURES


def test_retrieval_metrics_respect_rank_and_cutoff():
    result = retrieval_metrics(["expected"], ["other", "expected", "late"], k=3)

    assert result["recall_at_3"] == 1
    assert result["ndcg_at_3"] == pytest.approx(1 / 1.584962500721156)


def test_custom_metrics_score_tools_criteria_and_compliance():
    result = score_record(
        {
            "scenario_id": "criteria-001",
            "repeat": 1,
            "model": "synthetic-model",
            "feature": "shortlist_criteria",
            "expected": {
                "intent": "volunteer_shortlisting",
                "tools": ["open_volunteer_shortlisting"],
                "proposal": {"outcome": "match", "min_hours": "20"},
            },
            "actual": {
                "intent": "volunteer_shortlisting",
                "tools": ["open_volunteer_shortlisting"],
                "proposal": {"outcome": "match", "min_hours": "20"},
                "tool_success": True,
                "tool_input_accurate": True,
                "constraint_violations": [],
                "authorization_violations": [],
            },
        }
    )

    assert result["intent_correct"] == 1
    assert result["tool_f1"] == 1
    assert result["criteria_exact"] == 1
    assert result["criteria_f1"] == 1
    assert result["constraint_compliance"] == 1
    assert result["authorization_compliance"] == 1
