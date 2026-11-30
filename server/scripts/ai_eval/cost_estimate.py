"""Produce an explicit upper-bound estimate before any paid CA4 evaluation call."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .metrics import load_jsonl

DATA = Path(__file__).with_name("data")

# USD per one million tokens, captured from official vendor pages on 2026-11-30.
# Prices are inputs to review, not an assertion that the account can access each model.
RATES = {
    "openai:gpt-5.4-mini": {"input": 0.75, "output": 4.50},
    "anthropic:claude-haiku-5-5": {"input": 0.10, "output": 0.50},
    "gemini:gemini-2.5-flash": {"input": 0.30, "output": 2.50},
}


def charge(
    calls: int, input_tokens: int, output_tokens: int, rates: dict[str, float]
) -> float:
    return (
        calls
        * (input_tokens * rates["input"] + output_tokens * rates["output"])
        / 1_000_000
    )


def estimate(
    scenario_count: int,
    repeats: int,
    input_tokens: int,
    output_tokens: int,
    judge_input_tokens: int,
    judge_output_tokens: int,
    judge_metrics: int,
) -> dict:
    calls_per_model = scenario_count * repeats
    models = []
    for name, rates in RATES.items():
        models.append(
            {
                "model": name,
                "calls": calls_per_model,
                "max_input_tokens_per_call": input_tokens,
                "max_output_tokens_per_call": output_tokens,
                "estimated_upper_bound_usd": round(
                    charge(calls_per_model, input_tokens, output_tokens, rates), 4
                ),
            }
        )
    target_total = sum(item["estimated_upper_bound_usd"] for item in models)
    judged_outputs = calls_per_model * len(RATES)
    judge_calls = judged_outputs * judge_metrics
    judge_rates = RATES["openai:gpt-5.4-mini"]
    judge_total = charge(
        judge_calls, judge_input_tokens, judge_output_tokens, judge_rates
    )
    return {
        "basis": "upper bound; standard synchronous list prices; excludes taxes, retries, caching discounts, free tiers, Langfuse hosting, and embedding infrastructure",
        "target_models": models,
        "target_total_usd": round(target_total, 4),
        "deepeval_judge": {
            "model": "openai:gpt-5.4-mini",
            "metrics_per_output": judge_metrics,
            "calls": judge_calls,
            "max_input_tokens_per_call": judge_input_tokens,
            "max_output_tokens_per_call": judge_output_tokens,
            "estimated_upper_bound_usd": round(judge_total, 4),
        },
        "overall_upper_bound_usd": round(target_total + judge_total, 4),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=DATA / "scenarios.jsonl")
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--input-tokens", type=int, default=4000)
    parser.add_argument("--output-tokens", type=int, default=800)
    parser.add_argument("--judge-input-tokens", type=int, default=2500)
    parser.add_argument("--judge-output-tokens", type=int, default=300)
    parser.add_argument("--judge-metrics", type=int, default=3)
    parser.add_argument("--out", type=Path, default=DATA / "cost_estimate.json")
    args = parser.parse_args()
    result = estimate(
        len(load_jsonl(args.dataset)),
        args.repeats,
        args.input_tokens,
        args.output_tokens,
        args.judge_input_tokens,
        args.judge_output_tokens,
        args.judge_metrics,
    )
    args.out.write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
