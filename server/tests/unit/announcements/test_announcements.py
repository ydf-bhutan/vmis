from datetime import UTC, datetime
from types import SimpleNamespace
from typing import cast

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.modules.announcements.models import Announcement
from app.modules.announcements.schemas.announcement import (
    AnnouncementCreate,
    ScheduleInput,
)
from app.modules.announcements.services.announcement_rules import (
    validate_draft,
    validate_publish,
)
from app.modules.announcements.services.sanitizer import sanitize_html, visible_text


@pytest.mark.parametrize(
    "source,expected",
    [
        ("<p>Hello <strong>VMIS</strong></p>", "<p>Hello <strong>VMIS</strong></p>"),
        ("<script>alert(1)</script><p>Safe</p>", "<p>Safe</p>"),
        ('<a href="javascript:alert(1)">bad</a>', "<a>bad</a>"),
        (
            '<a href="https://example.org">good</a>',
            '<a href="https://example.org" target="_blank" rel="noopener noreferrer">good</a>',
        ),
        ('<p style="text-align: center; color:red">center</p>', "<p>center</p>"),
        (
            '<p style="text-align: right">right</p>',
            '<p style="text-align:right">right</p>',
        ),
        ("<img src=x onerror=alert(1)><p>text</p>", "<p>text</p>"),
    ],
)
def test_rich_text_sanitization(source, expected):
    assert sanitize_html(source) == expected


def test_visible_text_ignores_markup():
    assert visible_text("<p><br></p>") == ""
    assert visible_text("<h2> Notice </h2>") == "Notice"


@pytest.mark.parametrize(
    "changes",
    [
        {"unexpected": True},
        {"title": "x" * 201},
        {"content": "x" * 100_001},
        {"scheduled_at": "2026-10-11T10:00:00"},
        {"role_ids": ["b0c15ca9-0fd0-4e99-aa10-0ee202cd24e7"] * 2},
        {"attachment_file_ids": ["b0c15ca9-0fd0-4e99-aa10-0ee202cd24e7"] * 21},
    ],
)
def test_invalid_create_contract(changes):
    with pytest.raises(ValidationError):
        AnnouncementCreate(**changes)


def test_draft_contract_allows_partial_content_and_trims_title():
    row = AnnouncementCreate(title="  Draft title  ")
    assert row.title == "Draft title" and row.content == "" and row.action == "DRAFT"


def test_schedule_contract_requires_timezone():
    with pytest.raises(ValidationError):
        ScheduleInput(scheduled_at=datetime(2026, 10, 12, 10))  # noqa: DTZ001
    assert ScheduleInput(
        scheduled_at=datetime(2026, 10, 12, 10, tzinfo=UTC)
    ).scheduled_at.tzinfo


def test_draft_requires_a_title_or_visible_content():
    with pytest.raises(HTTPException, match="title or content"):
        validate_draft(" ", "<p><br></p>")
    validate_draft("Partial title", "")
    validate_draft("", "<p>Partial content</p>")


@pytest.mark.parametrize("content", ["", "<p> </p>", "<p>&nbsp;</p><br>"])
def test_publish_requires_a_description(content):
    with pytest.raises(HTTPException) as error:
        validate_publish(
            cast(
                Announcement,
                SimpleNamespace(
                    title="Service update", content=content, target_all=True
                ),
            ),
            has_audience=False,
        )
    assert error.value.detail == "Add a description before publishing"
