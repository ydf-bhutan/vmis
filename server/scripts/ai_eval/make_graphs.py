"""Create dependency-free SVG charts from actual result JSON only."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

RESULTS = Path(__file__).with_name("results")


def retrieval_chart(summary: dict, target: Path) -> None:
    metrics = [
        ("Recall@3", summary["recall_at_3_mean"]),
        ("NDCG@3", summary["ndcg_at_3_mean"]),
    ]
    bars = []
    for index, (label, value) in enumerate(metrics):
        y = 55 + index * 55
        width = round(value * 420, 2)
        bars.append(
            f'<text x="10" y="{y + 18}" font-size="14">{label}</text>'
            f'<rect x="100" y="{y}" width="420" height="24" fill="#e5e7eb" rx="3"/>'
            f'<rect x="100" y="{y}" width="{width}" height="24" fill="#2563eb" rx="3"/>'
            f'<text x="530" y="{y + 18}" font-size="14">{value:.3f}</text>'
        )
    target.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="620" height="190" role="img" '
        'aria-label="Keyword retrieval metrics"><rect width="100%" height="100%" fill="white"/>'
        '<text x="10" y="25" font-size="18" font-weight="bold">Keyword retrieval (actual offline run)</text>'
        + "".join(bars)
        + f'<text x="10" y="175" font-size="12">{summary["scenarios"]} scenarios × {summary["repeats"]} repeats</text></svg>\n',
        encoding="utf-8",
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", type=Path, default=RESULTS)
    args = parser.parse_args()
    summary = json.loads((args.results / "retrieval_keyword_summary.json").read_text())
    retrieval_chart(summary, args.results / "retrieval_keyword.svg")
    print(args.results / "retrieval_keyword.svg")


if __name__ == "__main__":
    main()
