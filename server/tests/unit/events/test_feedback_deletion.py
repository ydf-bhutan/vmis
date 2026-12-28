"""Deleting one event feedback response stays scoped and authorized."""

import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException
from sqlalchemy.dialects import postgresql

from app.modules.events.services import events as service


@pytest.mark.asyncio
async def test_delete_one_feedback_response_scopes_delete_to_event(monkeypatch):
    event_id = uuid.uuid4()
    feedback_id = uuid.uuid4()
    actor_id = uuid.uuid4()
    db = AsyncMock()
    db.scalar.return_value = feedback_id
    capture = AsyncMock()
    monkeypatch.setattr(service, "capture", capture)
    get_event = AsyncMock(return_value=SimpleNamespace(id=event_id, title="Example"))
    require_owner = AsyncMock()
    monkeypatch.setattr(service, "get_event", get_event)
    monkeypatch.setattr(service, "_require_owner_or_admin", require_owner)

    await service.delete_event_feedback_response(db, event_id, feedback_id, actor_id)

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
    monkeypatch.setattr(service, "get_event", AsyncMock(return_value=SimpleNamespace()))
    monkeypatch.setattr(service, "_require_owner_or_admin", AsyncMock())

    with pytest.raises(HTTPException) as error:
        await service.delete_event_feedback_response(
            db, uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
        )

    assert error.value.status_code == 404
    db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_delete_one_feedback_response_rejects_out_of_scope_actor(monkeypatch):
    db = AsyncMock()
    monkeypatch.setattr(service, "get_event", AsyncMock(return_value=SimpleNamespace()))
    monkeypatch.setattr(
        service,
        "_require_owner_or_admin",
        AsyncMock(side_effect=HTTPException(404, "Event not found")),
    )

    with pytest.raises(HTTPException) as error:
        await service.delete_event_feedback_response(
            db, uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
        )

    assert error.value.status_code == 404
    db.scalar.assert_not_awaited()
    db.commit.assert_not_awaited()
