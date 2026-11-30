"""Opt-in Langfuse dataset export. Never called by preparation or offline checks."""

from __future__ import annotations

import argparse
import os
from pathlib import Path

from langfuse import Langfuse

from .metrics import load_jsonl

DATA = Path(__file__).with_name("data")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=Path, default=DATA / "scenarios.jsonl")
    parser.add_argument("--name", default="vmis-ca4-v1")
    parser.add_argument(
        "--approved",
        action="store_true",
        help="Confirm owner review and paid-run approval",
    )
    args = parser.parse_args()
    if not args.approved:
        raise SystemExit(
            "Refusing upload without --approved after owner review and cost approval."
        )
    rows = load_jsonl(args.dataset)
    if any(row["ground_truth_status"] != "owner_approved" for row in rows):
        raise SystemExit(
            "Refusing upload: every scenario must have owner_approved ground truth."
        )
    required = ("LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY")
    if any(not os.environ.get(name) for name in required):
        raise SystemExit("Langfuse credentials are not configured.")
    client = Langfuse()
    client.create_dataset(
        name=args.name,
        description="VMIS CA4 privacy-safe source-reviewed evaluation scenarios",
        metadata={
            "scenario_count": len(rows),
            "repeats": 3,
            "contains_production_data": False,
        },
    )
    for row in rows:
        client.create_dataset_item(
            dataset_name=args.name,
            id=row["scenario_id"],
            input={
                "query": row["input"],
                "permissions": row.get("role_permissions", []),
            },
            expected_output=row["expected"],
            metadata={"feature": row["feature"], "source": row["source"]},
        )
    client.flush()
    print(f"Uploaded {len(rows)} synthetic items to Langfuse dataset {args.name!r}.")


if __name__ == "__main__":
    main()
