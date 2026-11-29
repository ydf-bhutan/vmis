import json
from contextlib import nullcontext
from datetime import date
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from fastapi.security import HTTPAuthorizationCredentials

from app.core.config import get_settings
from app.modules.assistant.agent import runner, tools
from app.modules.assistant.agent.capabilities import is_shortlisting_request
from app.modules.assistant.agent.events import VolunteerShortlistingEvent
from app.modules.assistant.providers import ProviderConfig
from app.modules.assistant.schemas import ChatMessage
from app.modules.assistant.services.evidence import Evidence
from app.modules.assistant.services.streaming import report_reply
from app.modules.reports.assistant_schemas import ReportContext, ReportQuestion

CONFIG = ProviderConfig(
    "compatible", "fixture", "https://provider.example/v1", "synthetic"
)
CREDENTIALS = HTTPAuthorizationCredentials(scheme="Bearer", credentials="synthetic")


@pytest.mark.parametrize(
    ("prompt", "expected"),
    [
        ("Pick two volunteers with at least 20 hours.", True),
        ("Find volunteers who have first aid.", True),
        ("I need volunteers aged 18 to 25.", True),
        ("Show volunteers who attended last month.", False),
        ("Help me shortlist volunteers.", True),
        ("How do I shortlist volunteers?", False),
        ("Can you explain how to shortlist volunteers?", False),
        ("How do I create an event?", False),
        ("Change a volunteer's name.", False),
        ("Archive our existing volunteer shortlist.", False),
        ("Restore the shortlist, then pick two volunteers with first aid.", True),
    ],
)
def test_operation_and_guidance_routing(prompt, expected):
    assert is_shortlisting_request(prompt) is expected


@pytest.mark.asyncio
@pytest.mark.parametrize("allowed", [True, False])
async def test_explicit_shortlist_request_never_reaches_chat_model(
    monkeypatch, allowed
):
    monkeypatch.setattr(runner, "can_shortlist", AsyncMock(return_value=allowed))
    monkeypatch.setattr(
        runner,
        "build_model",
        lambda *_: pytest.fail("Shortlist criteria reached the chat model"),
    )
    async with httpx.AsyncClient() as client:
        events = [
            item
            async for item in runner.stream_agent(
                CONFIG,
                [
                    ChatMessage(
                        role="user", content="Pick two volunteers with first aid."
                    )
                ],
                client,
                CREDENTIALS,
                get_settings(),
            )
        ]
    assert (
        any(isinstance(item, VolunteerShortlistingEvent) for item in events) is allowed
    )


@pytest.mark.asyncio
async def test_general_agent_has_two_tools_and_can_open_shortlisting(monkeypatch):
    calls = []
    monkeypatch.setattr(tools, "can_shortlist", AsyncMock(return_value=True))

    def handle(request):
        payload = json.loads(request.content)
        calls.append(payload)
        if len(calls) == 1:
            delta = {
                "role": "assistant",
                "tool_calls": [
                    {
                        "index": 0,
                        "id": "call_1",
                        "type": "function",
                        "function": {
                            "name": "open_volunteer_shortlisting",
                            "arguments": "{}",
                        },
                    }
                ],
            }
            finish = "tool_calls"
        else:
            delta = {"content": "Choose a shortlist."}
            finish = "stop"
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

    async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
        events = [
            item
            async for item in runner.stream_agent(
                CONFIG,
                [ChatMessage(role="user", content="I need a team for this activity.")],
                client,
                CREDENTIALS,
                get_settings(),
            )
        ]
    assert {tool["function"]["name"] for tool in calls[0]["tools"]} == {
        "search_platform_guides",
        "open_volunteer_shortlisting",
    }
    assert sum(isinstance(item, VolunteerShortlistingEvent) for item in events) == 1
    assert "Choose a shortlist." in events


@pytest.mark.asyncio
async def test_model_maps_reporting_question_to_scoped_tool(monkeypatch):
    client_context = ReportContext(
        date_from=date(2026, 1, 1), date_to=date(2026, 1, 31)
    )
    current_access = SimpleNamespace(digest=AsyncMock(return_value="fixture-scope"))
    monkeypatch.setattr(tools, "get_session_factory", lambda: lambda: nullcontext("db"))
    monkeypatch.setattr(tools, "get_current_user", AsyncMock(return_value="actor"))
    monkeypatch.setattr(
        tools, "get_vimo_report_access", AsyncMock(return_value=current_access)
    )
    monkeypatch.setattr(tools, "report_access_is_current", AsyncMock(return_value=True))
    read = AsyncMock(
        return_value={
            "totals": {"unique_participants": 4, "pending_attendance": 2},
            "filters": {"date_from": "2026-01-01", "date_to": "2026-01-31"},
            "sources": [
                {"label": "Activity reports", "href": "/dashboard/reports/events"}
            ],
        }
    )
    monkeypatch.setattr(tools, "read_reporting_evidence", read)
    requests = []

    def handle(request):
        request_body = json.loads(request.content)
        requests.append(request_body)
        if len(requests) == 1:
            delta = {
                "role": "assistant",
                "tool_calls": [
                    {
                        "index": 0,
                        "id": "call_report",
                        "type": "function",
                        "function": {
                            "name": "read_vmis_reports",
                            "arguments": json.dumps(
                                {
                                    "dataset": "activity",
                                    "window": {
                                        "date_from": "2026-01-01",
                                        "date_to": "2026-01-31",
                                    },
                                    "compare_with": {
                                        "date_from": "2025-12-01",
                                        "date_to": "2025-12-31",
                                    },
                                }
                            ),
                        },
                    }
                ],
            }
            finish = "tool_calls"
        else:
            tool_message = next(
                m for m in request_body["messages"] if m["role"] == "tool"
            )
            assert (
                json.loads(tool_message["content"])["totals"]["unique_participants"]
                == 4
            )
            delta = {"content": "Four unique participants."}
            finish = "stop"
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

    evidence = Evidence(reporting_enabled=True)
    async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
        result = [
            item
            async for item in runner.stream_agent(
                CONFIG,
                [ChatMessage(role="user", content="How did turnout change?")],
                client,
                CREDENTIALS,
                get_settings(),
                evidence,
                client_context,
            )
        ]
    assert result == ["Four unique participants."]
    assert read.await_args.args[2].compare_with.date_from == date(2025, 12, 1)
    assert read.await_args.args[3] == client_context
    assert not read.await_args.kwargs["include_excerpt"]
    assert evidence.snapshot()["report_scope"] == "fixture-scope"
    assert report_reply(
        result[0] + " [Invalid](/dashboard/users)", evidence.report_sources
    ) == (
        "Four unique participants. Invalid\n\n[Activity reports](/dashboard/reports/events)"
    )


def test_report_tool_exposes_calendar_date_objects_for_both_optional_windows():
    schema = ReportQuestion.model_json_schema()
    for field in ("window", "compare_with"):
        assert schema["properties"][field]["$ref"] == "#/$defs/Window"
        assert field not in schema["required"]
    assert schema["$defs"]["Window"]["required"] == ["date_from", "date_to"]
    assert ReportQuestion(dataset="activity", window=None).window is None


def test_report_month_references_use_actual_leap_year_and_keep_mention_order():
    assert runner.report_month_references(
        "Compare February 2025 with FEBRUARY 2024. Ignore February 2025 duplicates."
    ) == [
        {"date_from": "2025-02-01", "date_to": "2025-02-28"},
        {"date_from": "2024-02-01", "date_to": "2024-02-29"},
    ]
    assert runner.report_month_references("Count attendance on February 4, 2025.") == []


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
