import uuid
from datetime import UTC, date, datetime, timedelta

import pytest

from app.modules.assistant.actions import service as action_service
from app.modules.assistant.actions.base import ActionPreview, ActionRejected
from app.modules.assistant.actions.registry import HANDLERS
from app.modules.assistant.agent.context import (
    MAX_TOOL_CALLS,
    PageContext,
    ToolError,
)
from app.modules.assistant.agent.page import parse_page
from app.modules.assistant.agent.prompts import (
    SECTIONS,
    relative_periods,
    system_prompt,
)
from app.modules.assistant.models import AssistantAction
from app.modules.assistant.schemas.assistant import PersistentChatRequest
from app.modules.assistant.services.capability_access import Capability
from app.modules.assistant.services.evidence import MANAGED_EVENT_LIMIT
from tests.support.vimo import fake_live_actor, make_context

EVENT = uuid.UUID("0b6f7f8e-4f53-4c1f-9f7a-3d2d5b1e9a10")


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        (f"/dashboard/volunteer-events/{EVENT}", PageContext("volunteer_event", EVENT)),
        (f"/dashboard/events/{EVENT}/report", PageContext("managed_event", EVENT)),
        ("/dashboard/notifications/", PageContext("notifications")),
        ("/dashboard/events", PageContext("managed_events")),
        (f"/dashboard/announcements/{EVENT}", PageContext("announcement", EVENT)),
        (f"/dashboard/announcements/{EVENT}/edit", None),
        ("/dashboard", PageContext("overview")),
        ("/dashboard/users", None),
        ("/dashboard/events/not-a-uuid", None),
        (None, None),
    ],
)
def test_page_paths_become_recognised_hints_only(path, expected):
    assert parse_page(path) == expected


@pytest.mark.parametrize(
    "path",
    ["https://evil.example/dashboard", "/dashboard/../admin", "/dashboard?x=1", "/x"],
)
def test_chat_request_rejects_unsafe_page_paths(path):
    with pytest.raises(ValueError):
        PersistentChatRequest(
            conversation_id=uuid.uuid4(),
            turn_id=uuid.uuid4(),
            content="Hi",
            page_path=path,
        )


def test_prompt_describes_only_capabilities_the_turn_can_use():
    context = make_context(capabilities={Capability.GUIDANCE, Capability.ACTIONS})
    prompt = system_prompt(context, "Hello")
    assert SECTIONS[Capability.GUIDANCE] in prompt
    # Actions need a saved turn; reporting needs live report scope.
    assert SECTIONS[Capability.ACTIONS] not in prompt
    assert SECTIONS[Capability.COORDINATION] not in prompt
    context.turn = make_context(turn=True).turn
    assert SECTIONS[Capability.ACTIONS] in system_prompt(context, "Hello")

    reporting = make_context(capabilities={Capability.REPORTING})
    assert SECTIONS[Capability.REPORTING] not in system_prompt(reporting, "Hi")
    reporting.evidence.reporting_enabled = True
    assert SECTIONS[Capability.REPORTING] in system_prompt(reporting, "Hi")

    empty = make_context(capabilities=())
    assert "No VMIS tools are enabled" in system_prompt(empty, "Hi")


def test_relative_periods_handle_week_month_and_year_boundaries():
    # Friday 1 January 2027: the week and the previous month cross the year.
    periods = relative_periods(date(2027, 1, 1))
    assert periods["this week"] == ["2026-12-28", "2027-01-03"]
    assert periods["last week"] == ["2026-12-21", "2026-12-27"]
    assert periods["next week"] == ["2027-01-04", "2027-01-10"]
    assert periods["this weekend"] == ["2027-01-02", "2027-01-03"]
    assert periods["last month"] == ["2026-12-01", "2026-12-31"]
    assert periods["last year"] == ["2026-01-01", "2026-12-31"]
    assert relative_periods(date(2028, 2, 29))["this month"] == [
        "2028-02-01",
        "2028-02-29",
    ]
    assert relative_periods(date(2026, 12, 31))["this month"][1] == "2026-12-31"


def test_prompt_keeps_fixed_text_before_dates_so_providers_can_cache_it():
    context = make_context(capabilities={Capability.PERSONAL})
    prompt = system_prompt(context, "What is on this week?")
    assert prompt.index(SECTIONS[Capability.PERSONAL]) < prompt.index("Today is ")


def test_announcement_page_hint_names_the_announcement():
    context = make_context(capabilities={Capability.PERSONAL})
    context.page = parse_page(f"/dashboard/announcements/{EVENT}")
    prompt = system_prompt(context, "Summarize this")
    assert f"announcement_id is {EVENT}" in prompt
    assert "this announcement" in prompt


def test_prompt_page_hint_never_contains_the_raw_path():
    context = make_context(capabilities={Capability.PERSONAL})
    context.page = parse_page(f"/dashboard/volunteer-events/{EVENT}")
    prompt = system_prompt(context, "Can I join this event?")
    assert "an event's participant page" in prompt
    assert str(EVENT) in prompt
    assert "/dashboard/volunteer-events/" not in prompt


def test_turn_budget_and_managed_event_limit():
    context = make_context()
    for _ in range(MAX_TOOL_CALLS):
        context.count_tool_call()
    with pytest.raises(ToolError):
        context.count_tool_call()

    events = {uuid.uuid4() for _ in range(MANAGED_EVENT_LIMIT)}
    context.record_managed_events(events)
    context.record_managed_events(set(list(events)[:3]))
    assert context.evidence.managed_events == events
    with pytest.raises(ToolError):
        context.record_managed_events({uuid.uuid4()})


def test_action_status_is_derived_from_expiry_and_stale_execution():
    now = datetime(2026, 12, 18, 12, tzinfo=UTC)
    row = AssistantAction(
        id=uuid.uuid4(),
        kind="event.save",
        preview={
            "title": "Save Beach clean-up",
            "summary": "Adds it to your saved list.",
            "confirm_label": "Save event",
            "details": [],
        },
        status="pending",
        expires_at=now + timedelta(minutes=1),
        result=None,
    )
    assert action_service.action_read(row, now).status == "pending"
    row.expires_at = now
    assert action_service.action_read(row, now).status == "expired"
    row.status, row.decided_at = "executing", now - timedelta(seconds=30)
    assert action_service.action_read(row, now).status == "executing"
    row.decided_at = now - action_service.STALE_EXECUTION
    assert action_service.action_read(row, now).status == "interrupted"


def test_action_registry_is_an_explicit_allowlist():
    assert set(HANDLERS) == {
        "event.register",
        "event.join_waitlist",
        "event.withdraw",
        "event.save",
        "event.unsave",
        "notifications.mark_all_read",
        "announcement.create_draft",
        "event.submit_feedback",
        "event.close_registration",
        "event.reopen_registration",
    }
    tool_names = [handler.tool_name for handler in HANDLERS.values()]
    assert len(tool_names) == len(set(tool_names))
    assert all(name.startswith("request_") for name in tool_names)
    for handler in HANDLERS.values():
        assert handler.arguments.model_config.get("extra") == "forbid", handler.kind


class ProposalSession:
    """Answers the per-turn proposal count and records what would be saved."""

    def __init__(self, existing=0):
        self.existing = existing
        self.added = []
        self.committed = False

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        pass

    async def scalar(self, statement):
        if "count" in str(statement).lower():
            return self.existing
        return datetime(2026, 12, 18, 12, tzinfo=UTC)

    async def rollback(self):
        pass

    def add(self, row):
        self.added.append(row)

    async def commit(self):
        self.committed = True


@pytest.mark.asyncio
async def test_propose_validates_then_stores_a_pending_offer(monkeypatch):
    handler = HANDLERS["notifications.mark_all_read"]
    context = make_context(turn=True)
    session = ProposalSession()
    fake_live_actor(monkeypatch, context, {"assistant.actions.use"}, session=session)
    monkeypatch.setattr(
        type(handler),
        "prepare",
        lambda self, db, actor, arguments: _preview(),
    )
    proposal = await action_service.propose(
        context, handler, handler.arguments.model_validate({})
    )
    assert proposal.status == "pending" and session.committed
    (row,) = session.added
    assert row.owner_id == context.user_id
    assert row.turn_id == context.turn.turn_id
    assert row.expires_at - datetime(2026, 12, 18, 12, tzinfo=UTC) == (
        action_service.ACTION_TTL
    )


async def _preview():
    return ActionPreview("Mark notifications as read", "2 unread.", "Mark as read")


@pytest.mark.asyncio
async def test_propose_refuses_without_turn_over_limit_or_when_rejected(monkeypatch):
    handler = HANDLERS["notifications.mark_all_read"]
    arguments = handler.arguments.model_validate({})
    with pytest.raises(ToolError, match="saved conversation"):
        await action_service.propose(make_context(), handler, arguments)

    context = make_context(turn=True)
    full = ProposalSession(existing=action_service.MAX_PROPOSALS_PER_TURN)
    fake_live_actor(monkeypatch, context, set(), session=full)
    with pytest.raises(ToolError, match="maximum number of changes"):
        await action_service.propose(context, handler, arguments)
    assert not full.added

    async def reject(*_):
        raise ActionRejected("You have no unread notifications.")

    monkeypatch.setattr(type(handler), "prepare", reject)
    empty = ProposalSession()
    fake_live_actor(monkeypatch, context, set(), session=empty)
    with pytest.raises(ToolError, match="no unread notifications"):
        await action_service.propose(context, handler, arguments)
    assert not empty.added


@pytest.mark.asyncio
async def test_propose_rechecks_the_handler_permission(monkeypatch):
    handler = HANDLERS["announcement.create_draft"]
    context = make_context(permissions={"announcements.create"}, turn=True)
    session = ProposalSession()
    fake_live_actor(monkeypatch, context, set(), session=session)
    arguments = handler.arguments.model_validate(
        {"title": "Beach clean-up", "body": "Join us on Saturday morning."}
    )
    with pytest.raises(ToolError, match="unavailable"):
        await action_service.propose(context, handler, arguments)
    assert not session.added
