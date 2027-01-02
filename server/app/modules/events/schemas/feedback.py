import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.modules.events.schemas.limits import (
    EVENT_FEEDBACK_COMMENT_WORD_LIMIT,
    EVENT_FEEDBACK_OPTION_CHARACTER_LIMIT,
    EVENT_FEEDBACK_OPTION_WORD_LIMIT,
    EVENT_FEEDBACK_PARAGRAPH_CHARACTER_LIMIT,
    EVENT_FEEDBACK_QUESTION_CHARACTER_LIMIT,
    EVENT_FEEDBACK_QUESTION_WORD_LIMIT,
    feedback_word_count,
)


class EventFeedbackQuestion(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    id: uuid.UUID
    prompt: str = Field(
        min_length=1, max_length=EVENT_FEEDBACK_QUESTION_CHARACTER_LIMIT
    )
    response_type: Literal[
        "RATING",
        "YES_NO",
        "SINGLE_CHOICE",
        "MULTIPLE_CHOICE",
        "SHORT_TEXT",
        "LONG_TEXT",
    ] = "SHORT_TEXT"
    required: bool = True
    options: list[str] = Field(default_factory=list, max_length=8)
    rating_max: int = Field(default=5, ge=2, le=10)

    @field_validator("prompt")
    @classmethod
    def enforce_prompt_word_limit(cls, value: str) -> str:
        if feedback_word_count(value) > EVENT_FEEDBACK_QUESTION_WORD_LIMIT:
            raise ValueError("Feedback questions must be 30 words or fewer")
        return value

    @field_validator("options")
    @classmethod
    def clean_options(cls, value: list[str]) -> list[str]:
        options = [option.strip() for option in value if option.strip()]
        if any(
            len(option) > EVENT_FEEDBACK_OPTION_CHARACTER_LIMIT for option in options
        ):
            raise ValueError(
                "Each feedback answer option must be 2,000 characters or fewer"
            )
        if any(
            feedback_word_count(option) > EVENT_FEEDBACK_OPTION_WORD_LIMIT
            for option in options
        ):
            raise ValueError("Feedback answer options must be 20 words or fewer")
        if len(options) != len({option.casefold() for option in options}):
            raise ValueError("Answer options must be unique")
        return options

    @model_validator(mode="after")
    def validate_options(self):
        choice_type = self.response_type in {"SINGLE_CHOICE", "MULTIPLE_CHOICE"}
        if choice_type and not 2 <= len(self.options) <= 8:
            raise ValueError("Choice questions need between 2 and 8 options")
        if not choice_type and self.options:
            raise ValueError("Options are only supported for choice questions")
        return self


class EventFeedbackQuestionsInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    questions: list[EventFeedbackQuestion] = Field(max_length=9)

    @model_validator(mode="after")
    def unique_ids(self):
        ids = [question.id for question in self.questions]
        if len(ids) != len(set(ids)):
            raise ValueError("Feedback question IDs must be unique")
        return self


class EventFeedbackInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    overall_rating: int | None = Field(default=None, ge=1, le=5)
    organization_rating: int | None = Field(default=None, ge=1, le=5)
    relevance_rating: int | None = Field(default=None, ge=1, le=5)
    safety_rating: int | None = Field(default=None, ge=1, le=5)
    content: str | None = Field(
        default=None, max_length=EVENT_FEEDBACK_PARAGRAPH_CHARACTER_LIMIT
    )
    custom_answers: dict[str, Any] = Field(default_factory=dict, max_length=9)

    @field_validator("content")
    @classmethod
    def blank_content_is_optional(cls, value: str | None) -> str | None:
        if not value:
            return None
        if feedback_word_count(value) > EVENT_FEEDBACK_COMMENT_WORD_LIMIT:
            raise ValueError("Additional comments must be 300 words or fewer")
        return value


class EventFeedbackRead(BaseModel):
    id: uuid.UUID
    event_id: uuid.UUID
    volunteer_user_id: uuid.UUID
    volunteer_name: str
    content: str | None
    overall_rating: int | None
    organization_rating: int | None
    relevance_rating: int | None
    safety_rating: int | None
    custom_answers: dict[str, Any] = Field(default_factory=dict)
    submitted_at: datetime


class EventFeedbackAnswerRead(BaseModel):
    id: uuid.UUID
    answer: str
    submitted_at: datetime


class EventFeedbackRatingSummary(BaseModel):
    average: float | None
    distribution: list[int] = Field(min_length=2, max_length=10)


class EventFeedbackQuestionSummary(BaseModel):
    answered_count: int
    option_counts: dict[str, int] = Field(default_factory=dict)
    text_answers: list[str] = Field(default_factory=list, max_length=100)


class EventFeedbackSummary(BaseModel):
    total_responses: int
    ratings: dict[str, EventFeedbackRatingSummary] = Field(default_factory=dict)
    questions: dict[str, EventFeedbackQuestionSummary] = Field(default_factory=dict)


class EventMyFeedbackRead(BaseModel):
    event_id: uuid.UUID
    event_title: str
    event_start_at: datetime | None
    event_end_at: datetime | None
    timezone_name: str
    feedback: EventFeedbackRead | None
