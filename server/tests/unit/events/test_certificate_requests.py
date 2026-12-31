import uuid
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException

from app.modules.events.services import (
    certificate_request_views as certificate_request_views_service,
)
from app.modules.events.services import (
    certificate_requests as certificate_requests_service,
)


@pytest.mark.asyncio
async def test_admin_can_request_certificates_for_an_event_they_created(monkeypatch):
    actor_id = uuid.uuid4()
    event = SimpleNamespace(
        id=uuid.uuid4(),
        created_by_user_id=actor_id,
        status="COMPLETED",
        published_at=datetime.now(UTC),
        cancelled_at=None,
    )
    db = MagicMock()
    db.scalar = AsyncMock(side_effect=[None, 1])
    db.flush = AsyncMock()
    db.commit = AsyncMock()
    summary = AsyncMock()
    for module in (certificate_request_views_service, certificate_requests_service):
        monkeypatch.setattr(module, "_event", AsyncMock(return_value=event))
    monkeypatch.setattr(
        certificate_request_views_service,
        "get_user_permission_codes",
        AsyncMock(return_value={"events.update", "events.manage_all"}),
    )
    for module in (certificate_request_views_service, certificate_requests_service):
        monkeypatch.setattr(module, "_flag_missing_checkouts_for_review", AsyncMock())
    for module in (certificate_request_views_service, certificate_requests_service):
        monkeypatch.setattr(module, "request_summary", summary)
    monkeypatch.setattr(
        certificate_requests_service, "audit_certificate_request", AsyncMock()
    )

    await certificate_requests_service.submit_certificate_request(
        db, event.id, actor_id, "Recognize verified volunteer service."
    )

    request, outbox = (call.args[0] for call in db.add.call_args_list)
    assert outbox.topic == "certificate_request.REVIEW_REQUIRED"
    assert request.event_id == event.id
    assert request.requested_by_user_id == actor_id
    assert request.requested_recipient_count == 1
    db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_requester_cannot_approve_their_own_certificate_request(monkeypatch):
    actor_id = uuid.uuid4()
    request_id = uuid.uuid4()
    request = SimpleNamespace(decision="PENDING", requested_by_user_id=actor_id)
    db = MagicMock()
    monkeypatch.setattr(
        certificate_requests_service,
        "_lock_review",
        AsyncMock(return_value=(None, request)),
    )

    with pytest.raises(HTTPException) as error:
        await certificate_requests_service.decide_certificate_request(
            db, request_id, actor_id, recipient_version="reviewed-version"
        )

    assert error.value.status_code == 403
    assert request.decision == "PENDING"
    db.add_all.assert_not_called()
