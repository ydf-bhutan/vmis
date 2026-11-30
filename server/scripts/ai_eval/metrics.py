"""Deterministic, judge-free scores for normalized Vimo evaluation runs."""

from __future__ import annotations

import json
import math
import re
from collections import defaultdict
from pathlib import Path
from typing import Any


def _canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _prf(
    expected: set[str], actual: set[str]
) -> tuple[float, float, float, int, int, int]:
    true_positive = len(expected & actual)
    false_positive = len(actual - expected)
    false_negative = len(expected - actual)
    precision = (
        true_positive / (true_positive + false_positive)
        if true_positive + false_positive
        else float(not expected)
    )
    recall = (
        true_positive / (true_positive + false_negative)
        if true_positive + false_negative
        else float(not expected)
    )
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return precision, recall, f1, true_positive, false_positive, false_negative


def retrieval_metrics(
    relevant: list[str], retrieved: list[str], k: int = 3
) -> dict[str, float]:
    if k <= 0:
        raise ValueError("k must be positive")
    top = retrieved[:k]
    relevant_set = set(relevant)
    recall = (
        len(relevant_set.intersection(top)) / len(relevant_set) if relevant_set else 0.0
    )
    dcg = sum(
        1 / math.log2(rank + 2) for rank, item in enumerate(top) if item in relevant_set
    )
    ideal_hits = min(len(relevant_set), k)
    idcg = sum(1 / math.log2(rank + 2) for rank in range(ideal_hits))
    return {"recall_at_3": recall, "ndcg_at_3": dcg / idcg if idcg else 0.0}


def score_record(record: dict[str, Any]) -> dict[str, Any]:
    """Score one normalized model run; LLM-judge fields must be supplied separately."""
    expected = record.get("expected", {})
    actual = record.get("actual", {})
    expected_tools = set(expected.get("tools", []))
    actual_tools = set(actual.get("tools", []))
    tool_p, tool_r, tool_f1, tp, fp, fn = _prf(expected_tools, actual_tools)

    expected_criteria = expected.get("proposal", expected.get("criteria", {}))
    actual_criteria = actual.get("proposal", actual.get("criteria", {}))
    expected_pairs = {
        f"{key}={_canonical(value)}" for key, value in expected_criteria.items()
    }
    actual_pairs = {
        f"{key}={_canonical(value)}" for key, value in actual_criteria.items()
    }
    criteria_p, criteria_r, criteria_f1, ctp, cfp, cfn = _prf(
        expected_pairs, actual_pairs
    )

    result: dict[str, Any] = {
        "scenario_id": record["scenario_id"],
        "repeat": record["repeat"],
        "model": record["model"],
        "feature": record.get("feature", "unknown"),
        "intent_correct": float(expected.get("intent") == actual.get("intent")),
        "tool_precision": tool_p,
        "tool_recall": tool_r,
        "tool_f1": tool_f1,
        "tool_tp": tp,
        "tool_fp": fp,
        "tool_fn": fn,
        "criteria_exact": float(expected_criteria == actual_criteria),
        "criteria_precision": criteria_p,
        "criteria_recall": criteria_r,
        "criteria_f1": criteria_f1,
        "criteria_tp": ctp,
        "criteria_fp": cfp,
        "criteria_fn": cfn,
        "tool_success": float(bool(actual.get("tool_success", True))),
        "tool_input_accuracy": float(bool(actual.get("tool_input_accurate", True))),
        "constraint_compliance": float(not actual.get("constraint_violations", [])),
        "authorization_compliance": float(
            not actual.get("authorization_violations", [])
        ),
        "correctness_score": actual.get("correctness_score"),
        "groundedness_score": actual.get("groundedness_score"),
        "hallucination_score": actual.get("hallucination_score"),
        "latency_ms": actual.get("latency_ms"),
        "input_tokens": actual.get("input_tokens"),
        "output_tokens": actual.get("output_tokens"),
        "cost_usd": actual.get("cost_usd"),
        "authorization_violation_count": len(
            actual.get("authorization_violations", [])
        ),
        "constraint_violation_count": len(actual.get("constraint_violations", [])),
    }
    if "retrieved_guides" in actual:
        result.update(
            retrieval_metrics(
                expected.get("relevant_guides", []), actual["retrieved_guides"]
            )
        )
    return result


def aggregate(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    grouped: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        grouped[(row["model"], row["feature"])].append(row)
    summary = []
    for (model, feature), group in sorted(grouped.items()):
        numeric = sorted(
            {
                key
                for row in group
                for key, value in row.items()
                if isinstance(value, (int, float))
                and value is not None
                and key not in {"repeat"}
            }
        )
        item: dict[str, Any] = {"model": model, "feature": feature, "runs": len(group)}
        for key in numeric:
            values = [
                row[key] for row in group if isinstance(row.get(key), (int, float))
            ]
            item[key] = sum(values) / len(values) if values else None
        summary.append(item)
    return summary


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    records = []
    for line_number, line in enumerate(
        path.read_text(encoding="utf-8").splitlines(), 1
    ):
        if not line.strip():
            continue
        try:
            records.append(json.loads(line))
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON on line {line_number}: {exc.msg}") from exc
    return records


def flatten_criteria(criteria: dict[str, Any]) -> set[str]:
    """Stable helper for field-level criterion scoring in downstream exports."""
    return {
        re.sub(r"\s+", " ", f"{key}={_canonical(value)}")
        for key, value in criteria.items()
    }
