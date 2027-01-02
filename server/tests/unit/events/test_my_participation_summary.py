"""Participation counts include past session days across the whole account."""

import uuid
from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest
from sqlalchemy.dialects import postgresql

from app.modules.events.repositories import participation as repo


@pytest.mark.asyncio
async def test_summary_counts_pending_session_days_and_legacy_events():
    user_id = uuid.uuid4()
    now = datetime(2026, 11, 19, 12, tzinfo=UTC)
    db = AsyncMock()
    db.scalar.side_effect = [2, 3, 1]

    result = await repo.my_participation_summary(db, user_id, now)

    assert result == (2, 4)
    statements = [call.args[0] for call in db.scalar.call_args_list]
    assert len(statements) == 3
    for statement in statements:
        compiled = statement.compile(dialect=postgresql.dialect())
        assert user_id in compiled.params.values()
        assert "event_registrations.status" in str(compiled)
        assert "events.cancelled_at IS NULL" in str(compiled)
    session_sql = str(statements[1].compile(dialect=postgresql.dialect()))
    assert "event_sessions.end_at <=" in session_sql
    assert "LEFT OUTER JOIN event_session_attendance" in session_sql
    legacy_sql = str(statements[2].compile(dialect=postgresql.dialect()))
    assert "events.end_at <=" in legacy_sql
    assert "NOT (EXISTS" in legacy_sql
