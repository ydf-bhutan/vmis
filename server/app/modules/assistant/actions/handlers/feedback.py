"""Submit the user's own answers to an event's feedback questions."""

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

from app.core.config import Settings
from app.modules.assistant.actions.base import (
    ActionHandler,
    ActionOutcome,
    ActionPreview,
    ActionRejected,
)
from app.modules.assistant.actions.handlers.events import EventArguments
from app.modules.assistant.tools.common import clip
from app.modules.assistant.tools.projections import can_give_feedback
from app.modules.events.schemas import EventFeedbackInput, EventFeedbackQuestion
from app.modules.events.services import event_feedback, opportunities
from app.modules.events.services.event_feedback_rules import validated_answers

_YES_NO = {"yes": True, "true": True, "no": False, "false": False}


class FeedbackAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    # Matched by its text, so no ID is shown and an edited question never gets an
    # answer that was given to the earlier wording.
    question: str = Field(
        min_length=1,
        max_length=1000,
        description="The exact question text from the event's feedback_questions.",
    )
    # Text only: providers differ in how well they support mixed-type schemas.
    values: list[str] = Field(
        min_length=1,
        max_length=8,
        description="The user's answer. Use one entry: a rating number, 'yes' or 'no', "
        "an exact option or text. Use several entries only for multiple choice.",
    )


class FeedbackArguments(EventArguments):
    answers: list[FeedbackAnswer] = Field(min_length=1, max_length=9)
    comment: str | None = Field(
        default=None,
        max_length=2000,
        description="An extra comment in the user's own words, if they gave one.",
    )


def typed_answer(question: EventFeedbackQuestion, values: list[str]) -> object:
    """Convert the text to the question's type; the event rules then validate it."""
    if question.response_type == "MULTIPLE_CHOICE":
        return values
    if len(values) != 1:
        raise ActionRejected(f"Give one answer to “{question.prompt}”.")
    value = values[0]
    if question.response_type == "RATING":
        return int(value) if value.isdecimal() else value
    if question.response_type == "YES_NO":
        return _YES_NO.get(value.casefold(), value)
    return value


def _key(text: str) -> str:
    return " ".join(text.split()).casefold()


def typed_answers(
    questions: list[EventFeedbackQuestion], arguments: FeedbackArguments
) -> dict[str, object]:
    by_text = {_key(question.prompt): question for question in questions}
    if len(by_text) != len(questions):
        raise ActionRejected(
            "This event repeats a question, so give your feedback on the event page."
        )
    answers: dict[str, object] = {}
    for answer in arguments.answers:
        question = by_text.get(_key(answer.question))
        if question is None:
            raise ActionRejected(
                "An answer doesn't match this event's questions. Use their exact text."
            )
        if str(question.id) in answers:
            raise ActionRejected(f"Give one answer to “{question.prompt}”.")
        answers[str(question.id)] = typed_answer(question, answer.values)
    return answers


def readable(question: EventFeedbackQuestion, value: object) -> str:
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if question.response_type == "RATING":
        return f"{value} out of {question.rating_max}"
    if isinstance(value, list):
        return ", ".join(value)
    return clip(str(value), 600) or ""


class SubmitEventFeedback(ActionHandler[FeedbackArguments]):
    kind = "event.submit_feedback"
    tool_name = "request_event_feedback"
    description = (
        "Offer to submit the user's feedback for a completed event they attended. Read "
        "the questions with get_event_details first and use only answers the user gave. "
        "The user must confirm before anything is sent."
    )
    arguments = FeedbackArguments
    permissions = frozenset({"registrations.create"})

    async def prepare(self, db, actor, arguments):
        event = await opportunities.volunteer_event_detail(
            db, arguments.event_id, actor.user_id
        )
        if event.current_user_feedback is not None:
            raise ActionRejected("You've already given feedback for this event.")
        if not can_give_feedback(event):
            raise ActionRejected(
                "Feedback opens after the event ends, for volunteers marked present."
            )
        questions = event.feedback_questions
        answers = validated_answers(questions, typed_answers(questions, arguments))
        # Apply the form's own comment limits before showing the card.
        comment = EventFeedbackInput(content=arguments.comment).content
        details = [
            (question.prompt, readable(question, answers[str(question.id)]))
            for question in questions
            if str(question.id) in answers
        ]
        if comment:
            details.append(("Additional comments", comment))
        return ActionPreview(
            title=f"Submit feedback for {event.title}",
            summary="Check your answers. Feedback can't be changed after you submit it.",
            confirm_label="Submit feedback",
            details=details,
        )

    async def execute(self, db, actor, arguments, settings: Settings):
        event = await opportunities.volunteer_event_detail(
            db, arguments.event_id, actor.user_id
        )
        try:
            answers = typed_answers(event.feedback_questions, arguments)
        except ActionRejected:
            # The organizer edited the questions after the card was shown.
            raise HTTPException(
                409, "The feedback questions changed. Ask Vimo to start again."
            ) from None
        # End the read so the event service starts its own locked transaction.
        await db.rollback()
        await event_feedback.submit_event_feedback(
            db,
            arguments.event_id,
            EventFeedbackInput(content=arguments.comment, custom_answers=answers),
            actor.user_id,
        )
        return ActionOutcome(
            "Thank you. Your feedback was submitted.",
            f"/dashboard/volunteer-events/{arguments.event_id}",
            "Open event",
        )
