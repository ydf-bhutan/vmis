import io
import uuid
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from openpyxl import load_workbook  # type: ignore[import-untyped]

from app.modules.feedback import repositories as repo
from app.modules.feedback.services import analytics, csv_export, xlsx_export


def answer(prompt: str, value: int, metric: str, key: uuid.UUID):
    return SimpleNamespace(
        rating_value=value,
        text_value=None,
        question=SimpleNamespace(
            question_key=key,
            prompt=prompt,
            metric_key=metric,
            position=1,
            question_type="RATING",
        ),
    )


def written_answer(prompt: str, value: str, key: uuid.UUID):
    return SimpleNamespace(
        rating_value=None,
        text_value=value,
        question=SimpleNamespace(
            question_key=key,
            prompt=prompt,
            metric_key=None,
            position=2,
            question_type="TEXT",
        ),
    )


def submission(role: str, values: list[int], key: uuid.UUID):
    user = SimpleNamespace(
        id=uuid.uuid4(),
        username="volunteer",
        email="volunteer@example.com",
        profile=None,
    )
    return SimpleNamespace(
        id=uuid.uuid4(),
        user_id=user.id,
        user=user,
        role_code=role,
        submitted_at=datetime(2026, 11, 3, 10, 0, tzinfo=UTC),
        form_version=SimpleNamespace(version=1),
        answers=[answer("Overall", value, "OVERALL", key) for value in values],
    )


@pytest.mark.asyncio
async def test_analytics_uses_actual_answers(monkeypatch):
    key = uuid.uuid4()
    rows = [
        submission("VOLUNTEER", [5], key),
        submission("CLUSTER_COORDINATOR", [3], key),
    ]
    monkeypatch.setattr(repo, "all_submissions", AsyncMock(return_value=rows))
    result = await analytics(AsyncMock())
    assert result.total_submissions == 2
    assert result.average_overall == 4
    assert result.ratings[0].distribution[5] == 1
    assert result.trends[0].submissions == 2


@pytest.mark.asyncio
async def test_analytics_summarizes_written_questions(monkeypatch):
    rating_key = uuid.uuid4()
    written_key = uuid.uuid4()
    row = submission("VOLUNTEER", [5], rating_key)
    row.answers.append(written_answer("What should improve?", "Search", written_key))
    monkeypatch.setattr(repo, "all_submissions", AsyncMock(return_value=[row]))

    result = await analytics(AsyncMock())

    assert result.written[0].question_key == written_key
    assert result.written[0].prompt == "What should improve?"
    assert result.written[0].responses == 1
    assert result.written_respondents == 1


def test_csv_and_xlsx_exports_include_raw_question_answers():
    row = submission("VOLUNTEER", [4], uuid.uuid4())
    row.answers.append(
        written_answer(
            "What should improve?",
            '=HYPERLINK("https://example.invalid", "click")',
            uuid.uuid4(),
        )
    )
    csv_bytes = csv_export([row])
    assert b"question_text" in csv_bytes
    assert b"Overall" in csv_bytes
    assert b"'=HYPERLINK" in csv_bytes
    xlsx_bytes = xlsx_export([row])
    assert xlsx_bytes.startswith(b"PK")
    workbook = load_workbook(io.BytesIO(xlsx_bytes), read_only=True, data_only=False)
    rows = list(workbook["Feedback"].iter_rows(values_only=True))
    assert rows[-1][-1].startswith("'=HYPERLINK")
