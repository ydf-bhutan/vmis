import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException

from app.modules.onboarding.services.common import WorkflowActor
from app.modules.portfolio_records.routers import portfolio_records as routers


@pytest.mark.asyncio
async def test_review_avatar_checks_record_scope_before_signing(monkeypatch):
    subject = uuid.uuid4()
    db = AsyncMock()
    db.scalar.return_value = SimpleNamespace(user_id=subject)
    download = AsyncMock(return_value=None)
    monkeypatch.setattr(routers, "avatar_download", download)
    actor = WorkflowActor(
        uuid.uuid4(), frozenset({"portfolio_records.read_scoped"}), frozenset(), True
    )
    files = object()
    assert await routers.staff_avatar(
        uuid.uuid4(), actor=actor, db=db, files=files
    ) == {"data": None}
    download.assert_awaited_once_with(files, actor, user_id=subject)
    assert "portfolio_records.id" in str(db.scalar.call_args.args[0])


@pytest.mark.asyncio
async def test_review_avatar_denies_out_of_scope_record(monkeypatch):
    db = AsyncMock()
    db.scalar.return_value = None
    download = AsyncMock()
    monkeypatch.setattr(routers, "avatar_download", download)
    actor = WorkflowActor(
        uuid.uuid4(), frozenset({"portfolio_records.read_scoped"}), frozenset(), True
    )
    with pytest.raises(HTTPException) as error:
        await routers.staff_avatar(uuid.uuid4(), actor=actor, db=db, files=object())
    assert error.value.status_code == 404
    download.assert_not_awaited()
