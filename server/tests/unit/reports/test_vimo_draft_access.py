import asyncio
import json
import uuid
from contextlib import nullcontext
from datetime import date
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from fastapi import HTTPException

from app.modules.assistant.models import AssistantSettings
from app.modules.onboarding.services.common import WorkflowActor
from app.modules.reports.schemas.yvia_period import PeriodKey
from app.modules.reports.services import vimo


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("change", "error"),
    [(None, None), ("switch", 403), ("grant", 403), ("scope", 404), ("version", 409)],
)
async def test_overview_reauthorizes_after_provider_returns(monkeypatch, change, error):
    actor = WorkflowActor(
        uuid.uuid4(),
        frozenset({"reports.read", "assistant.reporting.use"}),
        frozenset({"CLUSTER_COORDINATOR"}),
        True,
    )
    current_actor = actor
    row = SimpleNamespace(
        enabled=True, disabled_capabilities=[], daily_request_limit=None
    )
    db = AsyncMock()
    db.expire = Mock()
    db.get.side_effect = lambda model, *_args, **_kwargs: (
        row if model is AssistantSettings else None
    )
    key = PeriodKey(
        organization_id=uuid.uuid4(),
        date_from=date(2026, 1, 1),
        date_to=date(2026, 1, 31),
    )
    report = SimpleNamespace(
        actions=["save"],
        version=1,
        evidence=SimpleNamespace(
            activities=[
                SimpleNamespace(total=3, outcomes=True, annexes=True, shared=False)
            ],
            missing_reports=0,
            new_volunteers=0,
            new_coordinators=0,
        ),
    )
    entered, finish = asyncio.Event(), asyncio.Event()

    async def provider(_config, messages, _http, **_kwargs):
        assert db.commit.await_count == 2
        assert (
            json.loads(messages[0].content)[
                "verified_attendance_records_from_submitted_activities"
            ]
            == 3
        )
        entered.set()
        await finish.wait()
        yield '{"overview":"One activity recorded three verified attendances."}'

    async def read_period(_db, requesting_actor, _key, _report_id):
        if not requesting_actor.roles:
            raise HTTPException(404, "Report not found")
        return SimpleNamespace(
            actions=report.actions, version=report.version, evidence=report.evidence
        )

    monkeypatch.setattr(vimo, "active_provider", AsyncMock(return_value=(object(), 1)))
    monkeypatch.setattr(vimo, "consume_request", AsyncMock())
    monkeypatch.setattr(vimo, "get_current_user", AsyncMock())
    monkeypatch.setattr(
        vimo, "get_actor", AsyncMock(side_effect=lambda *_: current_actor)
    )
    monkeypatch.setattr(vimo, "read_period", read_period)
    monkeypatch.setattr(vimo, "stream_text", provider)
    monkeypatch.setattr(vimo.admission, "provider_slot", lambda *_: nullcontext())
    task = asyncio.create_task(
        vimo.draft_overview(
            db, actor, key, None, None, SimpleNamespace(redis=None, http=None), None
        )
    )
    try:
        await asyncio.wait_for(entered.wait(), 2)
        if change == "switch":
            row.disabled_capabilities = ["reporting"]
        if change == "grant":
            current_actor = WorkflowActor(
                actor.user_id, frozenset({"reports.read"}), actor.roles, True
            )
        if change == "scope":
            current_actor = WorkflowActor(
                actor.user_id, actor.permissions, frozenset(), True
            )
        if change == "version":
            report.version = 2
        finish.set()
        if error is None:
            result = await task
            assert (
                result.overview == "One activity recorded three verified attendances."
            )
        else:
            with pytest.raises(HTTPException) as denied:
                await task
            assert denied.value.status_code == error
            assert "verified attendances" not in denied.value.detail
        vimo.get_actor.assert_awaited_once()
    finally:
        if not task.done():
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
