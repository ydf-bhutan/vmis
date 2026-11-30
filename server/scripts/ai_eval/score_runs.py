"""Score normalized CA4 run logs and export CSV/JSON summaries."""

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from pathlib import Path

from .deepeval_judges import judge_answer
from .metrics import aggregate, load_jsonl, score_record

RESULTS = Path(__file__).with_name("results")


def validate_matrix(records: list[dict], repeats: int, allow_partial: bool) -> None:
    counts = Counter((row["model"], row["scenario_id"]) for row in records)
    bad = {key: count for key, count in counts.items() if count != repeats}
    if bad and not allow_partial:
        raise ValueError(f"incomplete repeat matrix: {bad}")
    duplicate_runs = Counter(
        (row["model"], row["scenario_id"], row["repeat"]) for row in records
    )
    if any(count != 1 for count in duplicate_runs.values()):
        raise ValueError("duplicate model/scenario/repeat rows")


def export(rows: list[dict], output: Path) -> None:
    output.mkdir(parents=True, exist_ok=True)
    (output / "scores.json").write_text(
        json.dumps(rows, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    fields = sorted({key for row in rows for key in row})
    with (output / "scores.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    summary = aggregate(rows)
    (output / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    with (output / "summary.csv").open("w", newline="", encoding="utf-8") as handle:
        fields = sorted({key for row in summary for key in row})
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(summary)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "runs", type=Path, help="privacy-safe normalized JSONL execution log"
    )
    parser.add_argument("--output", type=Path, default=RESULTS)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--allow-partial", action="store_true")
    parser.add_argument("--deepeval", action="store_true")
    parser.add_argument("--judge-model", default="gpt-5.4-mini")
    parser.add_argument("--approved", action="store_true")
    args = parser.parse_args()
    records = load_jsonl(args.runs)
    validate_matrix(records, args.repeats, args.allow_partial)
    rows = []
    for record in records:
        if args.deepeval:
            if not args.approved:
                raise SystemExit("Refusing paid DeepEval calls without --approved.")
            actual = record.setdefault("actual", {})
            judged = judge_answer(
                query=record["input"],
                output=actual.get("answer", ""),
                expected=record.get("expected_answer", ""),
                evidence=actual.get("evidence", []),
                model=args.judge_model,
            )
            actual["correctness_score"] = judged["correctness"]["score"]
            actual["groundedness_score"] = judged["groundedness"]["score"]
            actual["hallucination_score"] = judged["hallucination"]["score"]
        rows.append(score_record(record))
    export(rows, args.output)
    print(f"Scored {len(rows)} runs into {args.output}")


if __name__ == "__main__":
    main()
