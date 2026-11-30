"""Run the cost-free keyword retrieval arm against production search logic."""

from __future__ import annotations

import argparse
import asyncio
import csv
import json
import statistics
import time
from pathlib import Path

from app.core.config import Settings
from app.modules.assistant.guidance.search import search_guides

from .metrics import load_jsonl, retrieval_metrics

DATA = Path(__file__).with_name("data")
RESULTS = Path(__file__).with_name("results")


async def run(dataset: Path, repeats: int) -> list[dict]:
    settings = Settings()
    scenarios = [
        row for row in load_jsonl(dataset) if row["feature"] == "guidance_retrieval"
    ]
    rows = []
    for repeat in range(1, repeats + 1):
        for scenario in scenarios:
            started = time.perf_counter()
            guides = await search_guides(
                None,
                settings,
                scenario["input"],
                set(scenario["role_permissions"]),
                None,
            )
            latency_ms = (time.perf_counter() - started) * 1000
            retrieved = [guide["id"] for guide in guides]
            scores = retrieval_metrics(
                scenario["expected"]["relevant_guides"], retrieved
            )
            rows.append(
                {
                    "scenario_id": scenario["scenario_id"],
                    "repeat": repeat,
                    "mode": "keyword",
                    "retrieved_guides": retrieved,
                    "latency_ms": latency_ms,
                    **scores,
                }
            )
    return rows


def export(rows: list[dict], output: Path) -> dict:
    output.mkdir(parents=True, exist_ok=True)
    raw = output / "retrieval_keyword_runs.jsonl"
    raw.write_text(
        "".join(json.dumps(row, sort_keys=True) + "\n" for row in rows),
        encoding="utf-8",
    )
    with (output / "retrieval_keyword_runs.csv").open(
        "w", newline="", encoding="utf-8"
    ) as handle:
        writer = csv.DictWriter(handle, fieldnames=rows[0].keys())
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {**row, "retrieved_guides": json.dumps(row["retrieved_guides"])}
            )
    summary = {
        "mode": "keyword",
        "scenarios": len({row["scenario_id"] for row in rows}),
        "repeats": len({row["repeat"] for row in rows}),
        "runs": len(rows),
        "recall_at_3_mean": statistics.fmean(row["recall_at_3"] for row in rows),
        "ndcg_at_3_mean": statistics.fmean(row["ndcg_at_3"] for row in rows),
        "latency_ms_mean": statistics.fmean(row["latency_ms"] for row in rows),
        "latency_ms_p95": sorted(row["latency_ms"] for row in rows)[
            max(0, int(len(rows) * 0.95) - 1)
        ],
    }
    (output / "retrieval_keyword_summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return summary


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=DATA / "scenarios.jsonl")
    parser.add_argument("--output", type=Path, default=RESULTS)
    parser.add_argument("--repeats", type=int, default=3, choices=range(1, 11))
    args = parser.parse_args()
    rows = asyncio.run(run(args.dataset, args.repeats))
    print(json.dumps(export(rows, args.output), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
