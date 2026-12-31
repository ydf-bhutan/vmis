"""Deleting one event feedback response stays scoped and authorized."""

import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException
from sqlalchemy.dialects import postgresql

from app.modules.events.services import attendance as attendance_service
from app.modules.events.services import (
    attendance_finalization as attendance_finalization_service,
)
from app.modules.events.services import attendance_imports as attendance_imports_service
from app.modules.events.services import attendance_scans as attendance_scans_service
from app.modules.events.services import (
    certificate_templates as certificate_templates_service,
)
from app.modules.events.services import event_access as event_access_service
from app.modules.events.services import (
    event_change_requests as event_change_requests_service,
)
from app.modules.events.services import event_drafts as event_drafts_service
from app.modules.events.services import event_edits as event_edits_service
from app.modules.events.services import event_feedback as event_feedback_service
from app.modules.events.services import event_lifecycle as event_lifecycle_service
from app.modules.events.services import event_publishing as event_publishing_service
from app.modules.events.services import event_report_views as event_report_views_service
from app.modules.events.services import event_reports as event_reports_service
from app.modules.events.services import opportunities as opportunities_service
from app.modules.events.services import participants as participants_service
from app.modules.events.services import registrations as registrations_service
from app.modules.events.services import waitlist as waitlist_service


@pytest.mark.asyncio
async def test_delete_one_feedback_response_scopes_delete_to_event(monkeypatch):
    event_id = uuid.uuid4()
    feedback_id = uuid.uuid4()
    actor_id = uuid.uuid4()
    db = AsyncMock()
    db.scalar.return_value = feedback_id
    capture = AsyncMock()
    for module in (
        event_drafts_service,
        event_reports_service,
        attendance_service,
        event_edits_service,
        registrations_service,
        waitlist_service,
        attendance_imports_service,
        attendance_finalization_service,
        attendance_scans_service,
        certificate_templates_service,
        event_feedback_service,
        event_lifecycle_service,
        event_publishing_service,
        event_change_requests_service,
    ):
        monkeypatch.setattr(module, "capture", capture)
    get_event = AsyncMock(return_value=SimpleNamespace(id=event_id, title="Example"))
    require_owner = AsyncMock()
    for module in (
        event_drafts_service,
        event_reports_service,
        participants_service,
        opportunities_service,
        registrations_service,
        waitlist_service,
        attendance_finalization_service,
        attendance_scans_service,
        event_report_views_service,
        event_feedback_service,
        event_lifecycle_service,
        event_publishing_service,
        event_change_requests_service,
    ):
        monkeypatch.setattr(module, "get_event", get_event)
    for module in (
        event_feedback_service,
        event_lifecycle_service,
        event_access_service,
        event_publishing_service,
    ):
        monkeypatch.setattr(module, "require_owner_or_admin", require_owner)

    await event_feedback_service.delete_event_feedback_response(
        db, event_id, feedback_id, actor_id
    )

    get_event.assert_awaited_once_with(db, event_id, lock=True)
    require_owner.assert_awaited_once()
    assert capture.await_args.kwargs["changes"] == {"target_id": str(feedback_id)}
    statement = db.scalar.call_args.args[0]
    compiled = statement.compile(dialect=postgresql.dialect())
    assert "event_feedback.event_id" in str(compiled)
    assert "event_feedback.id" in str(compiled)
    assert event_id in compiled.params.values()
    assert feedback_id in compiled.params.values()
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_delete_one_feedback_response_rejects_unknown_id(monkeypatch):
    db = AsyncMock()
    db.scalar.return_value = None
    for module in (
        event_drafts_service,
        event_reports_service,
        participants_service,
        opportunities_service,
        registrations_service,
        waitlist_service,
        attendance_finalization_service,
        attendance_scans_service,
        event_report_views_service,
        event_feedback_service,
        event_lifecycle_service,
        event_publishing_service,
        event_change_requests_service,
    ):
        monkeypatch.setattr(
            module, "get_event", AsyncMock(return_value=SimpleNamespace())
        )
    for module in (
        event_feedback_service,
        event_lifecycle_service,
        event_access_service,
        event_publishing_service,
    ):
        monkeypatch.setattr(module, "require_owner_or_admin", AsyncMock())

    with pytest.raises(HTTPException) as error:
        await event_feedback_service.delete_event_feedback_response(
            db, uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
        )

    assert error.value.status_code == 404
    db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_delete_one_feedback_response_rejects_out_of_scope_actor(monkeypatch):
    db = AsyncMock()
    for module in (
        event_drafts_service,
        event_reports_service,
        participants_service,
        opportunities_service,
        registrations_service,
        waitlist_service,
        attendance_finalization_service,
        attendance_scans_service,
        event_report_views_service,
        event_feedback_service,
        event_lifecycle_service,
        event_publishing_service,
        event_change_requests_service,
    ):
        monkeypatch.setattr(
            module, "get_event", AsyncMock(return_value=SimpleNamespace())
        )
    for module in (
        event_feedback_service,
        event_lifecycle_service,
        event_access_service,
        event_publishing_service,
    ):
        monkeypatch.setattr(
            module,
            "require_owner_or_admin",
            AsyncMock(side_effect=HTTPException(404, "Event not found")),
        )

    with pytest.raises(HTTPException) as error:
        await event_feedback_service.delete_event_feedback_response(
            db, uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
        )

    assert error.value.status_code == 404
    db.scalar.assert_not_awaited()
    db.commit.assert_not_awaited()
