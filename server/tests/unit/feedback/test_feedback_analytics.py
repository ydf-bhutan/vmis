import io
import uuid
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from openpyxl import load_workbook  # type: ignore[import-untyped]

from app.modules.feedback.repositories import feedback as repo
from app.modules.feedback.services.analytics import analytics
from app.modules.feedback.services.exports import (
    csv_export,
    export_table,
    tabular_csv,
    tabular_xlsx,
    xlsx_export,
)


def answer(prompt: str, value: int, metric: str, key: uuid.UUID):
    return SimpleNamespace(
        rating_value=value,
        text_value=None,
        selected_options=None,
        question=SimpleNamespace(
            question_key=key,
            prompt=prompt,
            metric_key=metric,
            position=1,
            question_type="RATING",
            is_active=True,
        ),
    )


def written_answer(prompt: str, value: str, key: uuid.UUID):
    return SimpleNamespace(
        rating_value=None,
        text_value=value,
        selected_options=None,
        question=SimpleNamespace(
            question_key=key,
            prompt=prompt,
            metric_key=None,
            position=2,
            question_type="TEXT",
            is_active=True,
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
    monkeypatch.setattr(repo, "all_filtered_submissions", AsyncMock(return_value=rows))
    monkeypatch.setattr(
        repo,
        "current_form",
        AsyncMock(
            return_value=SimpleNamespace(questions=[rows[0].answers[0].question])
        ),
    )
    result = await analytics(AsyncMock())
    assert result.total_submissions == 2
    assert result.respondents == 2
    assert result.active_questions == 1
    assert result.average_overall == 4
    assert result.ratings[0].distribution[5] == 1
    assert result.trends[0].submissions == 2


@pytest.mark.asyncio
@pytest.mark.parametrize("form", [None, SimpleNamespace(questions=[])])
async def test_analytics_without_questions_is_empty(monkeypatch, form):
    monkeypatch.setattr(repo, "all_filtered_submissions", AsyncMock(return_value=[]))
    monkeypatch.setattr(repo, "current_form", AsyncMock(return_value=form))
    result = await analytics(AsyncMock())
    assert result.total_submissions == 0
    assert result.active_questions == 0
    assert result.ratings == []
    assert result.written == []


@pytest.mark.asyncio
async def test_analytics_summarizes_written_questions(monkeypatch):
    rating_key = uuid.uuid4()
    written_key = uuid.uuid4()
    row = submission("VOLUNTEER", [5], rating_key)
    row.answers.append(written_answer("What should improve?", "Search", written_key))
    monkeypatch.setattr(repo, "all_filtered_submissions", AsyncMock(return_value=[row]))
    monkeypatch.setattr(
        repo,
        "current_form",
        AsyncMock(
            return_value=SimpleNamespace(questions=[a.question for a in row.answers])
        ),
    )

    result = await analytics(AsyncMock())

    assert result.written[0].question_key == written_key
    assert result.written[0].prompt == "What should improve?"
    assert result.written[0].responses == 1
    assert result.written_respondents == 1


@pytest.mark.asyncio
async def test_checkbox_analytics_counts_each_selection_once_per_respondent(
    monkeypatch,
):
    row = submission("VOLUNTEER", [], uuid.uuid4())
    q = SimpleNamespace(
        question_key=uuid.uuid4(),
        prompt="Pick",
        position=1,
        question_type="CHECKBOX",
        is_active=True,
        config={"options": ["A", "B"]},
    )
    row.answers = [
        SimpleNamespace(
            question=q, rating_value=None, text_value=None, selected_options=["A", "B"]
        )
    ]
    monkeypatch.setattr(repo, "all_filtered_submissions", AsyncMock(return_value=[row]))
    monkeypatch.setattr(
        repo, "current_form", AsyncMock(return_value=SimpleNamespace(questions=[q]))
    )
    result = await analytics(AsyncMock())
    assert result.choices[0].responses == 1
    assert result.choices[0].distribution == {"A": 1, "B": 1}
    _, rows = export_table([row], "summary")
    assert all(item[3:6] == [1, 100.0, 1] for item in rows)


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


def test_view_specific_exports_use_matching_shapes_and_safe_text():
    row = submission("VOLUNTEER", [4], uuid.uuid4())
    row.answers.append(
        written_answer("What should improve?", "=Unsafe formula", uuid.uuid4())
    )

    summary_headers, summary_rows = export_table([row], "summary")
    assert summary_headers[2:5] == ["rating", "response_count", "percentage"]
    assert next(item for item in summary_rows if item[2] == "4")[3:5] == [1, 100.0]

    question_headers, question_rows = export_table([row], "question")
    assert "response" in question_headers
    assert any(item[3] == "'=Unsafe formula" for item in question_rows)

    individual_headers, individual_rows = export_table([row], "individual")
    assert "What should improve?" in individual_headers
    assert individual_rows[0][-1] == "'=Unsafe formula"
    assert tabular_csv(question_headers, question_rows).startswith(b"\xef\xbb\xbf")
    assert tabular_xlsx(
        individual_headers, individual_rows, sheet_name="Individual"
    ).startswith(b"PK")
