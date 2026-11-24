from datetime import UTC, datetime, timedelta
from decimal import Decimal

from app.modules.service_hours.contributions import (
    combined_hours,
    duration,
    merge_windows,
)


def test_overlapping_credits_are_counted_once_in_the_combined_total():
    start = datetime(2026, 1, 1, tzinfo=UTC)

    def interval(first: int, last: int):
        return start + timedelta(hours=first), start + timedelta(hours=last)

    participation = [interval(0, 2), interval(1, 3)]
    coordination = [interval(2, 5), interval(3, 7), interval(7, 8)]
    # The fifth participation hour was credited without a reliable timestamp.
    assert combined_hours(Decimal(5), participation, coordination) == 9
    assert combined_hours(Decimal(4), participation, []) == 3
    assert duration(merge_windows(coordination)) == 6
