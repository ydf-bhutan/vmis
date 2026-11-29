"""Bounded HTTP benchmark against serve_verification's loopback API only.

Run from server/: uv run python -m scripts.load_verification --concurrency 10
No credentials, request bodies, or application configuration are read.
"""

import argparse
import concurrent.futures
import json
import math
import time
import urllib.error
import urllib.request
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

PATHS = ("/health/ready", "/api/v1/public/events?page=1&page_size=20")


def request(path: str) -> tuple[float, int]:
    start = time.perf_counter()
    try:
        with urllib.request.urlopen("http://127.0.0.1:58000" + path, timeout=10) as r:
            payload = json.loads(r.read())
            status = r.status if payload.get("success") is True else 0
    except urllib.error.HTTPError as error:
        status = error.code
    except (OSError, ValueError):
        status = 0
    return (time.perf_counter() - start) * 1000, status


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--concurrency", type=int, choices=range(1, 51), default=10)
    parser.add_argument("--requests", type=int, choices=range(1, 5001), default=200)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    runs = []
    for path in PATHS:
        for _ in range(5):
            if request(path)[1] != 200:
                raise SystemExit("Warm-up failed; start the isolated API first")
        start = time.perf_counter()
        with concurrent.futures.ThreadPoolExecutor(args.concurrency) as executor:
            samples = list(executor.map(request, [path] * args.requests))
        elapsed = time.perf_counter() - start
        latencies = sorted(sample[0] for sample in samples)
        statuses = Counter(sample[1] for sample in samples)
        runs.append(
            {
                "path": path,
                "requests": args.requests,
                "concurrency": args.concurrency,
                "elapsed_seconds": round(elapsed, 3),
                "requests_per_second": round(args.requests / elapsed, 2),
                "p50_ms": round(latencies[math.ceil(len(latencies) * 0.50) - 1], 2),
                "p95_ms": round(latencies[math.ceil(len(latencies) * 0.95) - 1], 2),
                "p99_ms": round(latencies[math.ceil(len(latencies) * 0.99) - 1], 2),
                "statuses": dict(statuses),
                "errors": args.requests - statuses[200],
            }
        )
    result = {
        "timestamp_utc": datetime.now(UTC).isoformat(),
        "scope": "Loopback HTTP, one API process, disposable PostgreSQL; synthetic data",
        "method": "Closed-loop thread pool; five warm-ups per path; nearest-rank percentiles",
        "runs": runs,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
    return int(any(run["errors"] for run in runs))


if __name__ == "__main__":
    raise SystemExit(main())
