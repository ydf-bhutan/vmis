import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException

from app.modules.volunteer_shortlists.services import shortlists as services


@pytest.mark.asyncio
async def test_delete_checks_owner_and_version_before_removing_members(monkeypatch):
    identifier = uuid.uuid4()
    actor = object()
    db = AsyncMock()
    row = SimpleNamespace(id=identifier, version=2, name="Finalists", status="ACTIVE")
    retrieve = AsyncMock(return_value=row)
    emit = AsyncMock()
    monkeypatch.setattr(services, "retrieve", retrieve)
    monkeypatch.setattr(services, "emit", emit)

    with pytest.raises(HTTPException) as error:
        await services.delete_shortlist(db, actor, identifier, 1)
    assert error.value.status_code == 409
    db.execute.assert_not_awaited()
    emit.assert_not_awaited()
    db.delete.assert_not_awaited()
    db.rollback.assert_awaited_once()

    db.reset_mock()
    db.execute.return_value = SimpleNamespace(rowcount=3)
    await services.delete_shortlist(db, actor, identifier, 2, kind="coordinator")
    retrieve.assert_awaited_with(db, actor, identifier, lock=True, kind="coordinator")
    db.execute.assert_awaited_once()
    emit.assert_awaited_once_with(
        db,
        actor,
        "volunteer_shortlist",
        identifier,
        "deleted",
        data={"kind": "coordinator"},
        target={"name": "Finalists"},
        recorder=services.capture,
        audit_changes={"status": "ACTIVE", "count": 3},
    )
    db.delete.assert_awaited_once_with(row)
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_delete_rolls_back_if_audit_fails(monkeypatch):
    identifier = uuid.uuid4()
    db = AsyncMock()
    monkeypatch.setattr(
        services,
        "retrieve",
        AsyncMock(
            return_value=SimpleNamespace(
                id=identifier, version=1, name="Finalists", status="ACTIVE"
            )
        ),
    )
    monkeypatch.setattr(
        services, "emit", AsyncMock(side_effect=RuntimeError("audit unavailable"))
    )
    with pytest.raises(RuntimeError, match="audit unavailable"):
        await services.delete_shortlist(db, object(), identifier, 1)
    db.rollback.assert_awaited_once()
    db.commit.assert_not_awaited()
    db.delete.assert_not_awaited()
