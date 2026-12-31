import csv
import re
import uuid
from io import BytesIO, StringIO
from typing import Literal

from fastapi import HTTPException
from openpyxl import Workbook
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.events.repositories import feedback as feedback_repo
from app.modules.events.schemas import EventFeedbackQuestion
from app.modules.events.services.event_feedback import (
    event_feedback_read,
    event_feedback_summary,
    feedback_questions,
    feedback_rating_id,
    get_feedback_question,
    visible_feedback_event,
)
from app.modules.events.services.spreadsheets import display_enum, spreadsheet_safe


def _feedback_export_answer(question: EventFeedbackQuestion, answer: object) -> str:
    if answer is None:
        return ""
    if isinstance(answer, bool):
        return "Yes" if answer else "No"
    if isinstance(answer, list):
        return "; ".join(str(option) for option in answer)
    if question.response_type == "RATING":
        return f"{answer}/{question.rating_max}"
    return str(answer)


async def export_event_feedback(
    db: AsyncSession,
    event_id: uuid.UUID,
    actor_id: uuid.UUID,
    *,
    file_format: Literal["csv", "xlsx"],
    view: Literal["summary", "question", "individual"],
    question_id: uuid.UUID | None,
    search: str | None,
    rating: int | None,
    has_comment: bool,
    sort_by: str,
) -> tuple[str, bytes]:
    event = await visible_feedback_event(db, event_id, actor_id)
    if view == "summary":
        summary = await event_feedback_summary(db, event)
        headers = ["Question", "Answer format", "Answered", "Option", "Responses"]
        rows = [
            [
                question.prompt,
                display_enum(question.response_type),
                str(result.answered_count),
                option,
                str(count),
            ]
            for question in feedback_questions(event)
            if not search or search.strip().casefold() in question.prompt.casefold()
            for result in [summary.questions[str(question.id)]]
            for option, count in (
                result.option_counts or {"": result.answered_count}
            ).items()
        ]
    else:
        if view == "question":
            if question_id is None:
                raise HTTPException(422, "Choose a feedback question to export")
            questions = [get_feedback_question(event, question_id)]
            feedback_rows = await feedback_repo.list_all_event_feedback(
                db,
                event.id,
                question_id=question_id,
                answer_search=search,
                sort_by=sort_by,
            )
        else:
            questions = feedback_questions(event)
            feedback_rows = await feedback_repo.list_all_event_feedback(
                db,
                event.id,
                search=search,
                rating=rating,
                has_comment=has_comment,
                sort_by=sort_by,
                rating_question_id=feedback_rating_id(event),
            )
        individual = view == "individual"
        headers = [
            "Volunteer",
            "Submitted at",
            *(
                f"Question {index + 1}: {question.prompt}"
                if individual
                else question.prompt
                for index, question in enumerate(questions)
            ),
        ]
        if individual:
            headers.append("Additional comment")
        rows = []
        for row in feedback_rows:
            feedback = event_feedback_read(row)
            values = [
                feedback.volunteer_name,
                feedback.submitted_at.isoformat(),
                *(
                    _feedback_export_answer(
                        question, feedback.custom_answers.get(str(question.id))
                    )
                    for question in questions
                ),
            ]
            if individual:
                values.append(feedback.content or "")
            rows.append(values)

    if file_format == "csv":
        output = StringIO(newline="")
        writer = csv.writer(output)
        writer.writerow([spreadsheet_safe(value) for value in headers])
        writer.writerows([spreadsheet_safe(value) for value in row] for row in rows)
        return event.title, output.getvalue().encode("utf-8-sig")

    workbook = Workbook(write_only=True)
    sheet = workbook.create_sheet(view.title())
    sheet.freeze_panes = "A2"
    for row in [headers, *rows]:
        sheet.append(
            [
                spreadsheet_safe(re.sub(r"[\x00-\x08\x0b-\x0c\x0e-\x1f]", "", value))
                for value in row
            ]
        )
    output_bytes = BytesIO()
    workbook.save(output_bytes)
    return event.title, output_bytes.getvalue()
