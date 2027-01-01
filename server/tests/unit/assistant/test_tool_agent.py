import asyncio
import json
import uuid
from contextlib import nullcontext
from datetime import UTC, date, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from fastapi import HTTPException
from pydantic import BaseModel

from app.modules.assistant.actions.schemas import ActionRead
from app.modules.assistant.agent import runner
from app.modules.assistant.agent.context import MAX_TOOL_CALLS
from app.modules.assistant.agent.events import (
    PROGRESS_LABELS,
    ActionProposed,
    LookupsFinished,
    ToolProgress,
    progress_for,
)
from app.modules.assistant.agent.middleware import model_middleware
from app.modules.assistant.agent.prompts import report_month_references
from app.modules.assistant.providers import ProviderConfig
from app.modules.assistant.schemas.assistant import ChatMessage
from app.modules.assistant.services.capability_access import Capability
from app.modules.assistant.services.streaming import report_reply
from app.modules.assistant.tools import actions as action_tools
from app.modules.assistant.tools import common
from app.modules.assistant.tools import reporting as reporting_tool
from app.modules.assistant.tools.registry import all_specs, build_tools
from app.modules.reports.schemas.assistant import ReportContext, ReportQuestion
from tests.support.vimo import make_context

CONFIG = ProviderConfig(
    "compatible", "fixture", "https://provider.example/v1", "synthetic"
)
VOLUNTEER = {"activities.read", "registrations.create", "registrations.cancel"}


def sse(delta, finish):
    frames = [
        {"choices": [{"index": 0, "delta": delta, "finish_reason": None}]},
        {"choices": [{"index": 0, "delta": {}, "finish_reason": finish}]},
    ]
    return httpx.Response(
        200,
        content="".join("data: " + json.dumps(frame) + "\n\n" for frame in frames)
        + "data: [DONE]\n\n",
        headers={"content-type": "text/event-stream"},
    )


def tool_call(name, arguments):
    return {
        "role": "assistant",
        "tool_calls": [
            {
                "index": 0,
                "id": f"call_{name}",
                "type": "function",
                "function": {"name": name, "arguments": json.dumps(arguments)},
            }
        ],
    }


def scripted(calls, first_tool, answer):
    def handle(request):
        calls.append(json.loads(request.content))
        if len(calls) == 1 and first_tool:
            return sse(tool_call(*first_tool), "tool_calls")
        return sse({"content": answer}, "stop")

    return handle


def names(context):
    return {tool.name for tool in build_tools(context)}


def test_tools_follow_capabilities_permissions_and_turn():
    guidance_only = make_context(capabilities={Capability.GUIDANCE})
    assert names(guidance_only) == {"search_knowledge_base"}

    volunteer = make_context(
        permissions=VOLUNTEER,
        capabilities={Capability.GUIDANCE, Capability.PERSONAL, Capability.ACTIONS},
    )
    offered = names(volunteer)
    assert {"find_volunteer_opportunities", "list_my_events"} <= offered
    # Without a saved turn there is nowhere to attach a confirmation.
    assert not any(name.startswith("request_") for name in offered)
    assert "list_managed_events" not in offered

    with_turn = make_context(
        permissions=VOLUNTEER,
        capabilities={Capability.PERSONAL, Capability.ACTIONS},
        turn=True,
    )
    assert {
        "request_event_registration",
        "request_event_withdrawal",
        "request_save_event",
        "request_mark_notifications_read",
    } <= names(with_turn)
    assert "request_announcement_draft" not in names(with_turn)


def test_registration_changes_need_coordination_and_the_event_permission():
    changes = {"request_close_registration", "request_reopen_registration"}
    both = {Capability.ACTIONS, Capability.COORDINATION}
    assert changes <= names(
        make_context(permissions={"events.update"}, capabilities=both, turn=True)
    )
    without_coordination = make_context(
        permissions={"events.update"}, capabilities={Capability.ACTIONS}, turn=True
    )
    assert not changes & names(without_coordination)
    assert not changes & names(make_context(capabilities=both, turn=True))


def test_every_lookup_has_its_own_progress_label():
    lookups = {s.name for s in all_specs() if not s.name.startswith("request_")}
    assert lookups == set(PROGRESS_LABELS)
    # An invented tool name must never reach the user.
    assert progress_for("made_up").label == "Checking VMIS"


def test_prompt_caching_applies_only_to_anthropic():
    def names_for(provider):
        config = ProviderConfig(provider, "m", "https://provider.example", "synthetic")
        return [type(item).__name__ for item in model_middleware(config)]

    assert names_for("openai") == ["SpendingMiddleware"]
    assert names_for("anthropic") == [
        "SpendingMiddleware",
        "AnthropicPromptCachingMiddleware",
    ]


def test_coordination_and_reporting_tools_need_their_own_grants():
    coordinator = make_context(
        permissions={"events.read"}, capabilities={Capability.COORDINATION}
    )
    assert {"list_managed_events", "summarize_event_feedback"} <= names(coordinator)
    assert "read_vmis_reports" not in names(coordinator)

    reporter = make_context(capabilities={Capability.REPORTING})
    assert names(reporter) == set()
    reporter.evidence.reporting_enabled = True
    assert names(reporter) == {"read_vmis_reports"}

    no_grant = make_context(capabilities={Capability.COORDINATION})
    assert names(no_grant) == set()


@pytest.mark.asyncio
async def test_tool_guard_returns_safe_messages_and_enforces_the_budget():
    class Empty(BaseModel):
        pass

    async def fail_with(exc):
        raise exc

    context = make_context()

    def tool(exc):
        return common.vimo_tool(
            context,
            name="probe",
            description="Probe",
            args_schema=Empty,
            run=lambda: fail_with(exc),
        )

    denied = await tool(HTTPException(403, "secret detail")).ainvoke({})
    assert "unavailable to this account" in denied and "secret" not in denied
    expired = await tool(HTTPException(401, "token")).ainvoke({})
    assert "sign in again" in expired
    timeout = await tool(TimeoutError()).ainvoke({})
    assert "temporarily unavailable" in timeout
    context.tool_calls = MAX_TOOL_CALLS
    assert "lookup limit" in await tool(RuntimeError()).ainvoke({})


@pytest.mark.asyncio
async def test_agent_offers_granted_tools_and_streams_an_action_proposal(monkeypatch):
    proposal = ActionRead(
        id=uuid.uuid4(),
        kind="notifications.mark_all_read",
        title="Mark notifications as read",
        summary="3 unread notifications will be marked as read.",
        confirm_label="Mark as read",
        details=[],
        status="pending",
        expires_at=datetime(2026, 12, 18, 12, tzinfo=UTC),
        result=None,
    )
    propose = AsyncMock(return_value=proposal)
    monkeypatch.setattr(action_tools.service, "propose", propose)
    context = make_context(
        permissions=VOLUNTEER,
        capabilities={Capability.GUIDANCE, Capability.PERSONAL, Capability.ACTIONS},
        turn=True,
    )
    calls = []
    handle = scripted(
        calls,
        ("request_mark_notifications_read", {}),
        "Confirm the card to mark them as read.",
    )
    async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
        context.http = client
        events = [
            item
            async for item in runner.stream_agent(
                CONFIG,
                [ChatMessage(role="user", content="Clear my notifications")],
                client,
                context,
            )
        ]
    offered = {tool["function"]["name"] for tool in calls[0]["tools"]}
    assert offered == names(context)
    assert [item.action for item in events if isinstance(item, ActionProposed)] == [
        proposal
    ]
    tool_message = next(m for m in calls[1]["messages"] if m["role"] == "tool")
    assert "Nothing has changed yet" in tool_message["content"]
    assert "Confirm the card to mark them as read." in events
    assert propose.await_args.args[0] is context


@pytest.mark.asyncio
async def test_model_maps_reporting_question_to_scoped_tool(monkeypatch):
    client_context = ReportContext(
        date_from=date(2026, 1, 1), date_to=date(2026, 1, 31)
    )
    current_access = SimpleNamespace(digest=AsyncMock(return_value="fixture-scope"))
    monkeypatch.setattr(
        reporting_tool, "get_session_factory", lambda: lambda: nullcontext("db")
    )
    monkeypatch.setattr(
        reporting_tool, "get_current_user", AsyncMock(return_value="actor")
    )
    monkeypatch.setattr(
        reporting_tool,
        "get_vimo_report_access",
        AsyncMock(return_value=current_access),
    )
    monkeypatch.setattr(
        reporting_tool, "report_access_is_current", AsyncMock(return_value=True)
    )
    read = AsyncMock(
        return_value={
            "totals": {"unique_participants": 4, "pending_attendance": 2},
            "filters": {"date_from": "2026-01-01", "date_to": "2026-01-31"},
            "sources": [
                {"label": "Activity reports", "href": "/dashboard/reports/events"}
            ],
        }
    )
    monkeypatch.setattr(reporting_tool, "read_reporting_evidence", read)
    arguments = {
        "dataset": "activity",
        "window": {"date_from": "2026-01-01", "date_to": "2026-01-31"},
        "compare_with": {"date_from": "2025-12-01", "date_to": "2025-12-31"},
    }
    calls = []
    handle = scripted(
        calls, ("read_vmis_reports", arguments), "Four unique participants."
    )
    context = make_context(capabilities={Capability.REPORTING})
    context.evidence.reporting_enabled = True
    context.report_context = client_context
    async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
        context.http = client
        result = [
            item
            async for item in runner.stream_agent(
                CONFIG,
                [ChatMessage(role="user", content="How did turnout change?")],
                client,
                context,
            )
        ]
    tool_message = next(m for m in calls[1]["messages"] if m["role"] == "tool")
    assert json.loads(tool_message["content"])["totals"]["unique_participants"] == 4
    progress, finished, answer = result
    assert finished == LookupsFinished()
    assert progress == ToolProgress("Reading live reports")
    assert answer == "Four unique participants."
    assert read.await_args.args[2].compare_with.date_from == date(2025, 12, 1)
    assert read.await_args.args[3] == client_context
    assert not read.await_args.kwargs["include_excerpt"]
    evidence = context.evidence
    assert evidence.snapshot()["report_scope"] == "fixture-scope"
    assert report_reply(
        answer + " [Invalid](/dashboard/users)", evidence.report_sources
    ) == (
        "Four unique participants. Invalid\n\n[Activity reports](/dashboard/reports/events)"
    )


@pytest.mark.asyncio
async def test_slow_tool_times_out_without_leaking_details():
    class Empty(BaseModel):
        pass

    async def slow():
        await asyncio.sleep(1)

    tool = common.vimo_tool(
        make_context(),
        name="slow",
        description="Slow",
        args_schema=Empty,
        run=slow,
        seconds=0.01,
    )
    assert "temporarily unavailable" in await tool.ainvoke({})


def test_report_tool_exposes_calendar_date_objects_for_both_optional_windows():
    schema = ReportQuestion.model_json_schema()
    for field in ("window", "compare_with"):
        assert schema["properties"][field]["$ref"] == "#/$defs/Window"
        assert field not in schema["required"]
    assert schema["$defs"]["Window"]["required"] == ["date_from", "date_to"]
    assert ReportQuestion(dataset="activity", window=None).window is None


def test_report_month_references_use_actual_leap_year_and_keep_mention_order():
    assert report_month_references(
        "Compare February 2025 with FEBRUARY 2024. Ignore February 2025 duplicates."
    ) == [
        {"date_from": "2025-02-01", "date_to": "2025-02-28"},
        {"date_from": "2024-02-01", "date_to": "2024-02-29"},
    ]
    assert report_month_references("Count attendance on February 4, 2025.") == []


def test_report_comparison_keeps_links_to_both_periods():
    current = "/dashboard/reports/events?date_from=2026-01-01"
    previous = "/dashboard/reports/events?date_from=2025-12-01"
    unrelated = "/dashboard/events/other"
    assert report_reply(
        f"Attendance rose by two. [Current]({current})",
        {
            current: "Activity reports",
            previous: "Comparison activity reports",
            unrelated: "Other record",
        },
        {current, previous},
    ) == (
        f"Attendance rose by two. [Activity reports]({current})\n\n"
        f"[Comparison activity reports]({previous})"
    )
