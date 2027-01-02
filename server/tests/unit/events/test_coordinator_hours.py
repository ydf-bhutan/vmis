from datetime import UTC, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import pytest

from app.modules.service_hours.services.coordinator_credit import coordinator_totals
from app.modules.service_hours.services.credit_windows import (
    combined_hours,
    duration,
    merge_windows,
)
from app.modules.service_hours.services.directory import directory_hours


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


@pytest.mark.asyncio
async def test_completed_event_credits_creator_without_a_contribution_record():
    start = datetime(2026, 1, 1, 9, tzinfo=UTC)
    event_id = uuid4()
    sessions = [
        SimpleNamespace(
            start_at=start, end_at=start + timedelta(hours=2), service_hours=Decimal(1)
        ),
        SimpleNamespace(
            start_at=start + timedelta(days=1),
            end_at=start + timedelta(days=1, hours=2),
            service_hours=Decimal("1.5"),
        ),
    ]
    db = AsyncMock()
    db.scalars.return_value = []
    db.execute.return_value = Mock()
    db.execute.return_value.all.return_value = [
        (event_id, start, sessions[1].end_at, Decimal("2.5"), session)
        for session in sessions
    ]
    assert await coordinator_totals(db, uuid4(), Decimal(0)) == (
        Decimal("2.50"),
        Decimal("2.50"),
    )


@pytest.mark.asyncio
async def test_directory_totals_merge_coordinator_intervals_and_include_verified_volunteer_hours():
    user_id, event_id = uuid4(), uuid4()
    start = datetime(2026, 1, 1, 9, tzinfo=UTC)
    contribution = SimpleNamespace(
        user_id=user_id,
        intervals=[
            {
                "start": start.isoformat(),
                "end": (start + timedelta(hours=2)).isoformat(),
            }
        ],
    )
    session = SimpleNamespace(
        start_at=start + timedelta(hours=1),
        end_at=start + timedelta(hours=3),
        service_hours=Decimal(2),
    )
    db = AsyncMock()
    db.scalars.return_value = [contribution]
    db.execute.side_effect = [
        [(user_id, Decimal("4.50"))],
        [(user_id, event_id, start, session.end_at, Decimal(2), session)],
    ]
    result = await directory_hours(db, [user_id, user_id])
    assert result[user_id] == (Decimal("4.50"), Decimal("3.00"))
