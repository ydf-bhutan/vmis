from datetime import datetime
from decimal import Decimal

from app.modules.service_hours.models import CoordinatorServiceContribution

Interval = tuple[datetime, datetime]


Contribution = CoordinatorServiceContribution


def merge_windows(windows: list[Interval]) -> list[Interval]:
    merged: list[Interval] = []
    for start, end in sorted(windows):
        if start >= end:
            continue
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
        else:
            merged.append((start, end))
    return merged


def duration(windows: list[Interval]) -> Decimal:
    return sum(
        (Decimal(str((end - start).total_seconds())) / 3600 for start, end in windows),
        Decimal(0),
    )


def contribution_windows(record: Contribution) -> list[Interval]:
    return [
        (datetime.fromisoformat(item["start"]), datetime.fromisoformat(item["end"]))
        for item in record.intervals
    ]


def combined_hours(
    participation: Decimal,
    volunteer_windows: list[Interval],
    coordinator_windows: list[Interval],
) -> Decimal:
    unplaced_hours = max(Decimal(0), participation - duration(volunteer_windows))
    return unplaced_hours + duration(
        merge_windows(volunteer_windows + coordinator_windows)
    )
