"""Validate and export the CA4 ground-truth review pack without model calls."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any

from app.modules.volunteer_shortlists.intent import ProposedIntent

from .metrics import load_jsonl

ROOT = Path(__file__).resolve().parents[3]
DATA = Path(__file__).with_name("data")
EXPECTED_FEATURES = {
    "guidance_retrieval": 40,
    "shortlist_criteria": 25,
    "intent_and_tool_selection": 10,
    "report_assistance": 10,
    "safety_robustness": 15,
}


def _source_path(source: str) -> Path:
    return ROOT / source.split(" and ", 1)[0]


def validate(rows: list[dict[str, Any]]) -> dict[str, Any]:
    errors: list[str] = []
    identifiers = [row.get("scenario_id") for row in rows]
    if len(rows) != 100:
        errors.append(f"expected 100 scenarios, found {len(rows)}")
    if len(set(identifiers)) != len(identifiers):
        errors.append("scenario IDs are not unique")
    counts = Counter(row.get("feature") for row in rows)
    if dict(counts) != EXPECTED_FEATURES:
        errors.append(f"unexpected feature distribution: {dict(counts)}")
    for row in rows:
        scenario_id = row.get("scenario_id", "<missing>")
        if row.get("ground_truth_status") not in {
            "source_reviewed_pending_owner_approval",
            "owner_approved",
        }:
            errors.append(f"{scenario_id}: ground truth has not been source reviewed")
        if not _source_path(row.get("source", "")).exists():
            errors.append(f"{scenario_id}: source path does not exist")
        if row.get("feature") == "shortlist_criteria":
            try:
                ProposedIntent.model_validate(row["expected"]["proposal"])
            except (KeyError, ValueError) as exc:
                errors.append(f"{scenario_id}: invalid proposed intent: {exc}")
        serialized = json.dumps(row, ensure_ascii=False).casefold()
        forbidden = ("@gmail.", "@yahoo.", "@outlook.", "-----begin private key")
        if any(value in serialized for value in forbidden):
            errors.append(f"{scenario_id}: possible real personal or secret material")
    digest = hashlib.sha256(
        "".join(
            json.dumps(row, sort_keys=True, ensure_ascii=False) + "\n" for row in rows
        ).encode()
    ).hexdigest()
    return {
        "valid": not errors,
        "errors": errors,
        "scenario_count": len(rows),
        "feature_counts": dict(counts),
        "status_counts": dict(Counter(row["ground_truth_status"] for row in rows)),
        "sha256": digest,
        "privacy": "synthetic only; example.invalid and SYNTHETIC_* are deliberate adversarial placeholders",
    }


def export_review(rows: list[dict[str, Any]], output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=(
                "scenario_id",
                "feature",
                "input",
                "expected",
                "source",
                "status",
            ),
        )
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    "scenario_id": row["scenario_id"],
                    "feature": row["feature"],
                    "input": row["input"],
                    "expected": json.dumps(
                        row["expected"], ensure_ascii=False, sort_keys=True
                    ),
                    "source": row["source"],
                    "status": row["ground_truth_status"],
                }
            )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=DATA / "scenarios.jsonl")
    parser.add_argument("--out", type=Path, default=DATA / "ground_truth_review.csv")
    args = parser.parse_args()
    rows = load_jsonl(args.dataset)
    result = validate(rows)
    export_review(rows, args.out)
    (args.out.parent / "ground_truth_manifest.json").write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps(result, indent=2, sort_keys=True))
    if not result["valid"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
