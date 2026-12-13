import uuid
from datetime import datetime
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)


class QuestionType(StrEnum):
    RATING = "RATING"
    TEXT = "TEXT"
    LINEAR_SCALE = "LINEAR_SCALE"
    MULTIPLE_CHOICE = "MULTIPLE_CHOICE"
    CHECKBOX = "CHECKBOX"
    SHORT_ANSWER = "SHORT_ANSWER"
    PARAGRAPH = "PARAGRAPH"


class MetricKey(StrEnum):
    OVERALL = "OVERALL"
    USABILITY = "USABILITY"
    FEATURES = "FEATURES"
    PERFORMANCE = "PERFORMANCE"
    USEFULNESS = "USEFULNESS"


Prompt = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)
]


class FeedbackQuestionRead(BaseModel):
    id: uuid.UUID
    question_key: uuid.UUID
    question_type: QuestionType
    prompt: str
    is_required: bool
    is_active: bool
    position: int
    text_limit: int | None
    metric_key: MetricKey | None
    rating_style: Literal["FACES"] | None = None
    options: list[str] = []
    scale_min: int | None = None
    scale_max: int | None = None
    scale_min_label: str | None = None
    scale_max_label: str | None = None
    has_answers: bool = False


class FeedbackFormRead(BaseModel):
    id: uuid.UUID
    version: int
    published_at: datetime | None
    questions: list[FeedbackQuestionRead]
    has_submitted: bool


class FeedbackAnswerInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question_id: uuid.UUID
    rating_value: int | None = Field(default=None, ge=0, le=10)
    text_value: str | None = None
    selected_options: list[str] | None = Field(
        default=None, min_length=1, max_length=50
    )

    @model_validator(mode="after")
    def one_value(self):
        if (
            sum(
                value is not None
                for value in (self.rating_value, self.text_value, self.selected_options)
            )
            != 1
        ):
            raise ValueError("Provide exactly one answer value")
        if self.text_value is not None:
            self.text_value = self.text_value.strip()
            if not self.text_value:
                raise ValueError("Written feedback is required")
            if len(self.text_value) > 1000:
                raise ValueError("Written feedback must be 1,000 characters or fewer")
            if any(
                (ord(character) < 32 and character not in "\n\r\t")
                or ord(character) == 127
                for character in self.text_value
            ):
                raise ValueError("Written feedback contains unsupported characters")
        return self


class FeedbackSubmissionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    form_version_id: uuid.UUID
    request_id: uuid.UUID
    answers: list[FeedbackAnswerInput] = Field(max_length=100)


class FeedbackAnswerRead(BaseModel):
    question_id: uuid.UUID
    question_key: uuid.UUID
    question_type: QuestionType
    question_prompt: str
    position: int
    rating_value: int | None
    text_value: str | None
    selected_options: list[str] | None = None
    scale_max: int | None = None


class FeedbackSubmissionSummary(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    user_name: str
    user_email: str
    role_code: str
    role_label: str
    form_version: int
    overall_rating: float | None
    written_excerpt: str | None
    submitted_at: datetime
    status: Literal["SUBMITTED"] = "SUBMITTED"


class FeedbackSubmissionRead(FeedbackSubmissionSummary):
    answers: list[FeedbackAnswerRead]


class FeedbackQuestionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question_key: uuid.UUID | None = None
    question_type: QuestionType
    prompt: Prompt
    is_required: bool = True
    is_active: bool = True
    position: int = Field(ge=1, le=100)
    text_limit: int | None = Field(default=None, ge=1, le=1000)
    metric_key: MetricKey | None = None
    rating_style: Literal["FACES"] | None = None
    options: list[str] = Field(default_factory=list, max_length=50)
    scale_min: int | None = Field(default=None, ge=0, le=1)
    scale_max: int | None = Field(default=None, ge=2, le=10)
    scale_min_label: str | None = Field(default=None, max_length=100)
    scale_max_label: str | None = Field(default=None, max_length=100)

    @field_validator("prompt")
    @classmethod
    def meaningful_prompt(cls, value: str) -> str:
        if not any(character.isalnum() for character in value):
            raise ValueError("Questions must include letters or numbers")
        return value

    @model_validator(mode="after")
    def valid_configuration(self):
        if self.question_type in (
            QuestionType.TEXT,
            QuestionType.SHORT_ANSWER,
            QuestionType.PARAGRAPH,
        ):
            if self.text_limit is None:
                raise ValueError("Text questions require a character limit")
            if self.metric_key is not None:
                raise ValueError("Text questions cannot be analytics metrics")
        elif self.text_limit is not None:
            raise ValueError("Only text questions can have a character limit")
        if self.question_type != QuestionType.RATING and self.metric_key is not None:
            raise ValueError("Only rating questions can be analytics metrics")
        if self.question_type != QuestionType.RATING and self.rating_style is not None:
            raise ValueError("Faces are only available for five-point ratings")
        if self.question_type in (QuestionType.MULTIPLE_CHOICE, QuestionType.CHECKBOX):
            self.options = [option.strip() for option in self.options]
            if (
                len(self.options) < 2
                or any(not option or len(option) > 200 for option in self.options)
                or len(set(self.options)) != len(self.options)
            ):
                raise ValueError(
                    "Provide at least two distinct options of at most 200 characters"
                )
        elif self.options:
            raise ValueError("Options are only allowed for choice questions")
        if self.question_type == QuestionType.LINEAR_SCALE:
            if self.scale_min is None or self.scale_max is None:
                raise ValueError("Linear scale requires a minimum and maximum")
        elif any(
            value is not None
            for value in (
                self.scale_min,
                self.scale_max,
                self.scale_min_label,
                self.scale_max_label,
            )
        ):
            raise ValueError("Scale settings are only allowed for linear scales")
        return self


class FeedbackSettingsSave(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_version: int
    questions: list[FeedbackQuestionInput] = Field(min_length=1, max_length=100)

    @model_validator(mode="after")
    def unique_questions(self):
        positions = [question.position for question in self.questions]
        keys = [
            question.question_key
            for question in self.questions
            if question.question_key
        ]
        metrics = [
            question.metric_key for question in self.questions if question.metric_key
        ]
        if len(positions) != len(set(positions)):
            raise ValueError("Question positions must be unique")
        if len(keys) != len(set(keys)):
            raise ValueError("Question keys must be unique")
        if len(metrics) != len(set(metrics)):
            raise ValueError("Analytics metrics must be unique")
        if not any(question.is_active for question in self.questions):
            raise ValueError("At least one question must be active")
        return self


class FeedbackSettingsRead(BaseModel):
    published_version: int
    editable_version: int
    has_unpublished_changes: bool
    published_at: datetime | None
    questions: list[FeedbackQuestionRead]


class RatingDistribution(BaseModel):
    question_key: uuid.UUID
    prompt: str
    position: int
    average: float | None
    responses: int
    distribution: dict[int, int]


class RoleComparison(BaseModel):
    role_code: str
    role_label: str
    submissions: int
    average_rating: float | None


class TrendPoint(BaseModel):
    date: str
    submissions: int


class WrittenQuestionSummary(BaseModel):
    question_key: uuid.UUID
    prompt: str
    position: int
    responses: int


class ChoiceDistribution(BaseModel):
    question_key: uuid.UUID
    prompt: str
    position: int
    question_type: QuestionType
    responses: int
    distribution: dict[str, int]


class FeedbackAnalytics(BaseModel):
    total_submissions: int
    respondents: int
    active_questions: int
    written_respondents: int
    average_overall: float | None
    average_usability: float | None
    average_features: float | None
    average_performance: float | None
    ratings: list[RatingDistribution]
    written: list[WrittenQuestionSummary]
    choices: list[ChoiceDistribution] = []
    roles: list[RoleComparison]
    trends: list[TrendPoint]


class QualitativeAnswerRead(BaseModel):
    submission_id: uuid.UUID
    question_key: uuid.UUID
    question_prompt: str
    response: str
    user_name: str
    role_code: str
    role_label: str
    submitted_at: datetime
