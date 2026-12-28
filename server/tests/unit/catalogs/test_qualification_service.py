"""Qualification mutations require permission and emit audit/outbox records."""

import uuid
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import HTTPException

from app.modules.audit.models import AuditOutbox
from app.modules.onboarding.models import WorkflowEvent
from app.modules.onboarding.services.common import WorkflowActor
from app.modules.qualifications.models.qualification import Qualification
from app.modules.qualifications.services import qualifications


def actor(*permissions):
    return WorkflowActor(uuid.uuid4(), frozenset(permissions), frozenset(), False)


@pytest.mark.asyncio
async def test_deactivation_requires_permission_before_database_access():
    db = AsyncMock()
    with pytest.raises(HTTPException) as error:
        await qualifications.set_active(db, actor(), uuid.uuid4(), False)
    assert error.value.status_code == 403
    db.scalar.assert_not_awaited()


@pytest.mark.asyncio
async def test_deactivation_commits_with_audit_and_outbox(monkeypatch):
    row = Qualification(id=uuid.uuid4(), name="Certificate", is_active=True)
    db = AsyncMock()
    db.add = Mock()
    db.execute.return_value = Mock(
        one_or_none=Mock(return_value=None),
        mappings=Mock(return_value=Mock(one_or_none=Mock(return_value=None))),
    )
    db.scalars.return_value = []
    monkeypatch.setattr(qualifications.repo, "get", AsyncMock(return_value=row))

    result = await qualifications.set_active(
        db, actor("qualifications.deactivate"), row.id, False
    )

    assert result.is_active is False
    records = [call.args[0] for call in db.add.call_args_list]
    assert len(records) == 2
    assert any(
        isinstance(record, AuditOutbox)
        and record.payload["action"] == "DEACTIVATED"
        and record.payload["changes"]
        == {"before": {"is_active": True}, "after": {"is_active": False}}
        for record in records
    )
    assert any(
        isinstance(record, WorkflowEvent)
        and record.topic == "qualification.DEACTIVATED"
        for record in records
    )
    db.commit.assert_awaited_once()
