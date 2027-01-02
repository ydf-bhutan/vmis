"""Event settings and automatic record finalization, with persistence mocked."""

import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy.dialects import postgresql

from app.modules.audit.models import AuditOutbox
from app.modules.audit.schemas.audit_log import AuditEvent
from app.modules.events.schemas.settings import EventSettingsUpdate
from app.modules.events.services import settings as service


def _db(row=None):
    db = AsyncMock()
    db.add = Mock()
    db.get.return_value = row
    db.execute.return_value = Mock(
        one_or_none=Mock(return_value=None),
        mappings=Mock(return_value=Mock(one_or_none=Mock(return_value=None))),
    )
    db.scalars.return_value = []
    return db


def _row(**values):
    defaults = {
        "auto_finalize_enabled": True,
        "auto_finalize_after_days": 14,
        "minimum_gap_minutes": 60,
        "admins_earn_service_hours": False,
        "version": 1,
        "updated_at": datetime.now(UTC),
        "updated_by_user_id": None,
    }
    return SimpleNamespace(**(defaults | values))


@pytest.mark.asyncio
async def test_defaults_apply_until_settings_are_saved():
    settings = await service.read_event_settings(_db())
    assert settings.auto_finalize_enabled is True
    assert settings.auto_finalize_after_days == 14
    assert settings.admins_earn_service_hours is False
    assert settings.version == 0 and settings.updated_at is None


@pytest.mark.parametrize("days", [0, 91])
def test_waiting_period_is_bounded(days):
    with pytest.raises(ValidationError):
        EventSettingsUpdate(
            auto_finalize_enabled=True, auto_finalize_after_days=days, version=0
        )


@pytest.mark.asyncio
async def test_saving_bumps_the_version_and_audits_changed_fields():
    row = _row()
    db = _db()
    db.scalar.side_effect = [None, row]  # Row already existed, then locked.
    actor = uuid.uuid4()
    saved = await service.update_event_settings(
        db,
        actor,
        EventSettingsUpdate(
            auto_finalize_enabled=True,
            auto_finalize_after_days=30,
            minimum_gap_minutes=90,
            admins_earn_service_hours=True,
            version=1,
        ),
    )
    assert saved.minimum_gap_minutes == row.minimum_gap_minutes == 90
    assert (saved.auto_finalize_after_days, saved.version) == (30, 2)
    assert row.updated_by_user_id == actor
    audit = db.add.call_args.args[0]
    assert isinstance(audit, AuditOutbox)
    audit = AuditEvent.model_validate(audit.payload)
    assert audit.entity_type == "event_settings"
    assert audit.changes == {
        "before": {
            "auto_finalize_after_days": 14,
            "minimum_gap_minutes": 60,
            "admins_earn_service_hours": False,
        },
        "after": {
            "auto_finalize_after_days": 30,
            "minimum_gap_minutes": 90,
            "admins_earn_service_hours": True,
        },
        "version": 2,
    }
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_a_stale_version_is_rejected_without_saving():
    row = _row(version=3)
    db = _db()
    db.scalar.side_effect = [None, row]
    with pytest.raises(HTTPException) as error:
        await service.update_event_settings(
            db,
            uuid.uuid4(),
            EventSettingsUpdate(
                auto_finalize_enabled=False, auto_finalize_after_days=14, version=2
            ),
        )
    assert error.value.status_code == 409
    assert row.auto_finalize_enabled is True
    db.commit.assert_not_awaited()
    db.rollback.assert_awaited_once()


@pytest.mark.asyncio
async def test_nothing_is_finalized_when_automatic_finalizing_is_off():
    db = _db(_row(auto_finalize_enabled=False))
    assert await service.finalize_due_events(db) == 0
    db.scalars.assert_not_awaited()


@pytest.mark.asyncio
async def test_due_events_are_finalized_by_the_system_and_audited():
    event = SimpleNamespace(id=uuid.uuid4(), status="COMPLETED", archived_at=None)
    db = _db(_row(auto_finalize_after_days=7))
    db.scalars.return_value = [event]
    before = datetime.now(UTC)

    assert await service.finalize_due_events(db, limit=5) == 1

    assert event.status == "ARCHIVED" and event.archived_at >= before
    audit = db.add.call_args.args[0]
    assert isinstance(audit, AuditOutbox)
    audit = AuditEvent.model_validate(audit.payload)
    assert audit.actor_user_id is None and audit.action == "FINALIZED"
    assert audit.actor_snapshot == {"name": "VMIS event finalization worker"}
    assert audit.changes == {
        "from": "COMPLETED",
        "to": "ARCHIVED",
        "automatic": True,
        "after_days": 7,
    }
    db.commit.assert_awaited_once()

    query = db.scalars.await_args.args[0]
    sql = str(query.compile(dialect=postgresql.dialect()))
    assert "FOR UPDATE SKIP LOCKED" in sql
    assert "events.archived_at IS NULL" in sql
    assert "events.cancelled_at IS NULL" in sql
    assert "events.attendance_finalized_at IS NOT NULL" in sql
    assert "NOT (EXISTS" in sql and "attendance_review_required IS true" in sql
    params = query.compile(dialect=postgresql.dialect()).params
    assert params["status_1"] == "COMPLETED"
    assert query._limit == 5
    cutoff = next(value for value in params.values() if isinstance(value, datetime))
    assert (
        before - timedelta(days=7, seconds=5)
        < cutoff
        <= datetime.now(UTC) - (timedelta(days=7))
    )


@pytest.mark.asyncio
async def test_finalized_events_reject_service_hour_reviews():
    from app.modules.service_hours.schemas.service_hour import ServiceHourReviewInput
    from app.modules.service_hours.services import service_hours as hours

    event = SimpleNamespace(
        status="ARCHIVED",
        published_at=datetime.now(UTC),
        cancelled_at=None,
        sessions=[],
    )
    db = _db()
    data = ServiceHourReviewInput.model_construct(decision="APPROVE")
    with pytest.raises(HTTPException, match="records are finalized") as error:
        await hours.review_service_hours(db, event, uuid.uuid4(), data, uuid.uuid4())
    assert error.value.status_code == 409
    db.scalar.assert_not_awaited()


@pytest.mark.parametrize("status,blocked", [("ARCHIVED", True), ("COMPLETED", False)])
def test_attendance_files_are_locked_once_records_are_finalized(status, blocked):
    from app.modules.events.services import attendance_records as event_service

    event = SimpleNamespace(status=status)
    if blocked:
        with pytest.raises(HTTPException) as error:
            event_service.require_records_not_finalized(event)
        assert error.value.status_code == 409
    else:
        event_service.require_records_not_finalized(event)
