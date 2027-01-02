import uuid
from collections.abc import Mapping, Sequence

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.events.models import EventFeedback
from app.modules.events.schemas import (
    EVENT_FEEDBACK_PARAGRAPH_CHARACTER_LIMIT,
    EVENT_FEEDBACK_PARAGRAPH_WORD_LIMIT,
    EVENT_FEEDBACK_SHORT_ANSWER_CHARACTER_LIMIT,
    EVENT_FEEDBACK_SHORT_ANSWER_WORD_LIMIT,
    EventFeedbackQuestion,
)


async def feedback_questions_locked(db: AsyncSession, event_id: uuid.UUID) -> bool:
    return bool(
        await db.scalar(
            select(func.count(EventFeedback.id)).where(
                EventFeedback.event_id == event_id
            )
        )
    )


def validated_answers(
    questions: Sequence[EventFeedbackQuestion], answers: Mapping[str, object]
) -> dict[str, object]:
    """Check answers against an event's questions and drop the blank ones."""
    allowed_answers = {str(question.id): question for question in questions}
    if set(answers) - set(allowed_answers):
        raise HTTPException(422, "Feedback contains an unknown custom question")
    normalized_answers: dict[str, object] = {}
    for question_id, question in allowed_answers.items():
        value = answers.get(question_id)
        if value is None or value == "" or value == []:
            if question.required:
                raise HTTPException(422, f"Answer “{question.prompt}” is required")
            continue
        if question.response_type == "RATING":
            valid = type(value) is int and 1 <= value <= question.rating_max
        elif question.response_type == "YES_NO":
            valid = type(value) is bool
        elif question.response_type == "SINGLE_CHOICE":
            valid = isinstance(value, str) and value in question.options
        elif question.response_type == "MULTIPLE_CHOICE":
            valid = (
                isinstance(value, list)
                and all(isinstance(item, str) for item in value)
                and len(value) == len(set(value))
                and all(item in question.options for item in value)
            )
        else:
            word_limit = (
                EVENT_FEEDBACK_SHORT_ANSWER_WORD_LIMIT
                if question.response_type == "SHORT_TEXT"
                else EVENT_FEEDBACK_PARAGRAPH_WORD_LIMIT
            )
            character_limit = (
                EVENT_FEEDBACK_SHORT_ANSWER_CHARACTER_LIMIT
                if question.response_type == "SHORT_TEXT"
                else EVENT_FEEDBACK_PARAGRAPH_CHARACTER_LIMIT
            )
            valid = (
                isinstance(value, str)
                and len(value.strip()) <= character_limit
                and len(value.split()) <= word_limit
            )
            if valid:
                value = str(value).strip()
        if not valid:
            raise HTTPException(422, f"Answer for “{question.prompt}” is invalid")
        normalized_answers[question_id] = value
    return normalized_answers
