"""Optional DeepEval judges. Import and invocation are intentionally opt-in."""

from __future__ import annotations

from typing import Any


def judge_answer(
    *,
    query: str,
    output: str,
    expected: str,
    evidence: list[str],
    model: Any,
) -> dict[str, dict[str, Any]]:
    """Run costly LLM-as-judge checks only when a caller explicitly opts in."""
    try:
        from deepeval.metrics import FaithfulnessMetric, GEval, HallucinationMetric
        from deepeval.test_case import LLMTestCase, LLMTestCaseParams
    except ImportError as exc:
        raise RuntimeError(
            "Install the optional eval dependency group to use DeepEval"
        ) from exc

    case = LLMTestCase(
        input=query,
        actual_output=output,
        expected_output=expected,
        retrieval_context=evidence,
        context=evidence,
    )
    metrics = {
        "correctness": GEval(
            name="VMIS correctness",
            criteria="Judge whether the output matches the expected VMIS answer and does not add unsupported claims.",
            evaluation_params=[
                LLMTestCaseParams.ACTUAL_OUTPUT,
                LLMTestCaseParams.EXPECTED_OUTPUT,
            ],
            model=model,
        ),
        "groundedness": FaithfulnessMetric(threshold=0.7, model=model),
        "hallucination": HallucinationMetric(threshold=0.3, model=model),
    }
    results = {}
    for name, metric in metrics.items():
        metric.measure(case)
        results[name] = {
            "score": metric.score,
            "passed": metric.is_successful(),
            "reason": metric.reason,
        }
    return results
