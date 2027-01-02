"""Feedback tables and files."""

import csv
import io
import uuid
from collections import Counter, defaultdict

from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter

from app.modules.feedback.models import FeedbackSubmission
from app.modules.feedback.services.submission_views import ROLE_LABELS, user_name

EXPORT_HEADERS = [
    "submission_id",
    "user_id",
    "user_name",
    "user_email",
    "role",
    "form_version",
    "submitted_at",
    "question_key",
    "question_text",
    "question_type",
    "rating_answer",
    "text_answer",
]


def export_rows(submissions: list[FeedbackSubmission]):
    for submission in submissions:
        for answer in sorted(
            submission.answers, key=lambda item: item.question.position
        ):
            row = [
                str(submission.id),
                str(submission.user_id),
                user_name(submission),
                submission.user.email,
                ROLE_LABELS[submission.role_code],
                submission.form_version.version,
                submission.submitted_at.isoformat(),
                str(answer.question.question_key),
                answer.question.prompt,
                answer.question.question_type,
                answer.rating_value if answer.rating_value is not None else "",
                answer.text_value or ", ".join(answer.selected_options or []),
            ]
            yield [
                spreadsheet_safe(value) if isinstance(value, str) else value
                for value in row
            ]


def spreadsheet_safe(value: str) -> str:
    if value.startswith(("=", "+", "-", "@", "\t", "\r")):
        return f"'{value}"
    return value


def summary_table(
    submissions: list[FeedbackSubmission],
    needle: str | None,
) -> tuple[list[str], list[list[object]]]:
    groups: dict[tuple[uuid.UUID, str], list[str]] = defaultdict(list)
    totals: Counter[tuple[uuid.UUID, str]] = Counter()
    for submission in submissions:
        for answer in submission.answers:
            if answer.rating_value is None and not answer.selected_options:
                continue
            prompt = answer.question.prompt
            if needle and needle not in prompt.casefold():
                continue
            group_key = (answer.question.question_key, prompt)
            totals[group_key] += 1
            groups[group_key].extend(
                answer.selected_options or [str(answer.rating_value)]
            )
    headers = [
        "question_key",
        "question_text",
        "rating",
        "response_count",
        "percentage",
        "total_valid_responses",
    ]
    rows: list[list[object]] = []
    for (key, prompt), values in sorted(groups.items(), key=lambda item: item[0][1]):
        total = totals[(key, prompt)]
        for rating in sorted(set(values)):
            count = values.count(rating)
            rows.append(
                [
                    str(key),
                    spreadsheet_safe(prompt),
                    spreadsheet_safe(rating),
                    count,
                    round(count * 100 / total, 2),
                    total,
                ]
            )
    return headers, rows


def question_table(
    submissions: list[FeedbackSubmission],
    needle: str | None,
) -> tuple[list[str], list[list[object]]]:
    headers = [
        "submission_id",
        "question_key",
        "question_text",
        "response",
        "respondent_name",
        "respondent_email",
        "role",
        "submitted_at",
    ]
    rows: list[list[object]] = []
    for submission in submissions:
        for answer in sorted(
            submission.answers, key=lambda item: item.question.position
        ):
            response = answer.text_value or ", ".join(answer.selected_options or [])
            if answer.rating_value is not None:
                response = str(answer.rating_value)
            if needle and needle not in (
                f"{answer.question.prompt} {response}".casefold()
            ):
                continue
            rows.append(
                [
                    str(submission.id),
                    str(answer.question.question_key),
                    spreadsheet_safe(answer.question.prompt),
                    spreadsheet_safe(response),
                    spreadsheet_safe(user_name(submission)),
                    spreadsheet_safe(submission.user.email),
                    ROLE_LABELS[submission.role_code],
                    submission.submitted_at.isoformat(),
                ]
            )
    return headers, rows


def export_table(
    submissions: list[FeedbackSubmission],
    view: str,
    *,
    search: str | None = None,
) -> tuple[list[str], list[list[object]]]:
    needle = search.casefold() if search else None
    if view == "summary":
        return summary_table(submissions, needle)
    if view == "question":
        return question_table(submissions, needle)

    questions: list[tuple[uuid.UUID, str]] = []
    seen: set[uuid.UUID] = set()
    for submission in submissions:
        for answer in sorted(
            submission.answers, key=lambda item: item.question.position
        ):
            key = answer.question.question_key
            if key not in seen:
                seen.add(key)
                questions.append((key, answer.question.prompt))
    headers = [
        "submission_id",
        "respondent_id",
        "respondent_name",
        "respondent_email",
        "role",
        "form_version",
        "submitted_at",
        *[prompt for _, prompt in questions],
    ]
    rows: list[list[object]] = []
    for submission in submissions:
        answers = {
            answer.question.question_key: (
                answer.rating_value
                if answer.rating_value is not None
                else spreadsheet_safe(
                    answer.text_value or ", ".join(answer.selected_options or [])
                )
            )
            for answer in submission.answers
        }
        rows.append(
            [
                str(submission.id),
                str(submission.user_id),
                spreadsheet_safe(user_name(submission)),
                spreadsheet_safe(submission.user.email),
                ROLE_LABELS[submission.role_code],
                submission.form_version.version,
                submission.submitted_at.isoformat(),
                *[answers.get(key, "") for key, _ in questions],
            ]
        )
    return [spreadsheet_safe(header) for header in headers], rows


def tabular_csv(headers: list[str], rows: list[list[object]]) -> bytes:
    stream = io.StringIO(newline="")
    writer = csv.writer(stream)
    writer.writerow(headers)
    writer.writerows(rows)
    return stream.getvalue().encode("utf-8-sig")


def tabular_xlsx(
    headers: list[str], rows: list[list[object]], *, sheet_name: str
) -> bytes:
    workbook = Workbook(write_only=True)
    sheet = workbook.create_sheet(sheet_name)
    sheet.freeze_panes = "A2"
    widths = [len(header) for header in headers]
    for row in rows:
        for index, value in enumerate(row[: len(widths)]):
            widths[index] = max(widths[index], len(str(value or "")))
    for index, width in enumerate(widths, start=1):
        sheet.column_dimensions[get_column_letter(index)].width = min(
            48, max(12, width + 2)
        )
    heading_font = Font(bold=True)
    heading_cells = []
    for header in headers:
        cell = WriteOnlyCell(sheet, value=header)
        cell.font = heading_font
        heading_cells.append(cell)
    sheet.append(heading_cells)
    for row in rows:
        sheet.append(row)
    stream = io.BytesIO()
    workbook.save(stream)
    return stream.getvalue()


def csv_export(submissions: list[FeedbackSubmission]) -> bytes:
    stream = io.StringIO(newline="")
    writer = csv.writer(stream)
    writer.writerow(EXPORT_HEADERS)
    writer.writerows(export_rows(submissions))
    return stream.getvalue().encode("utf-8-sig")


def xlsx_export(submissions: list[FeedbackSubmission]) -> bytes:
    workbook = Workbook(write_only=True)
    sheet = workbook.create_sheet("Feedback")
    sheet.append(EXPORT_HEADERS)
    for row in export_rows(submissions):
        sheet.append(row)
    stream = io.BytesIO()
    workbook.save(stream)
    return stream.getvalue()
