import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.modules.feedback.schemas.feedback import (
    FeedbackAnswerInput,
    FeedbackQuestionInput,
    FeedbackSettingsSave,
    FeedbackSubmissionCreate,
)
from app.modules.feedback.services.submissions import (
    submission_retry_after,
    submitter_role,
    validate_answers,
)
from app.modules.onboarding.services.common import WorkflowActor


def actor(*, permissions=(), roles=()):
    return WorkflowActor(uuid.uuid4(), frozenset(permissions), frozenset(roles), True)


def question(kind: str, *, required: bool = True, limit: int | None = None):
    return SimpleNamespace(
        id=uuid.uuid4(),
        is_active=True,
        is_required=required,
        question_type=kind,
        prompt=f"{kind} question",
        text_limit=limit,
    )


def submission(form_id: uuid.UUID, answers: list[FeedbackAnswerInput]):
    return FeedbackSubmissionCreate(
        form_version_id=form_id,
        request_id=uuid.uuid4(),
        answers=answers,
    )


def test_submitter_uses_feedback_cohort_without_requiring_a_grant():
    assert submitter_role(actor(roles={"ADMIN"})) == "AUTHENTICATED_USER"
    assert submitter_role(actor(roles={"APPLICANT"})) == "AUTHENTICATED_USER"
    assert (
        submitter_role(
            actor(
                roles={"VOLUNTEER", "CLUSTER_COORDINATOR"},
            )
        )
        == "CLUSTER_COORDINATOR"
    )


def test_required_optional_and_answer_type_validation():
    rating = question("RATING")
    optional_text = question("TEXT", required=False, limit=100)
    values = validate_answers(
        [rating, optional_text],
        submission(
            uuid.uuid4(),
            [
                FeedbackAnswerInput(question_id=rating.id, rating_value=5),
                FeedbackAnswerInput(
                    question_id=optional_text.id,
                    text_value="Helpful optional feedback",
                ),
            ],
        ),
    )
    assert values[rating.id] == (5, None, None)

    with pytest.raises(HTTPException, match="Required feedback is missing"):
        validate_answers(
            [rating, optional_text],
            submission(
                uuid.uuid4(),
                [
                    FeedbackAnswerInput(
                        question_id=optional_text.id, text_value="Optional answer"
                    )
                ],
            ),
        )


@pytest.mark.parametrize("value", ["", "   "])
def test_meaningless_written_feedback_is_rejected(value: str):
    with pytest.raises(ValidationError):
        FeedbackAnswerInput(question_id=uuid.uuid4(), text_value=value)


def test_rating_and_text_bounds_are_enforced():
    with pytest.raises(ValidationError):
        FeedbackAnswerInput(question_id=uuid.uuid4(), rating_value=11)
    assert (
        FeedbackAnswerInput(question_id=uuid.uuid4(), text_value="a").text_value == "a"
    )
    assert (
        FeedbackAnswerInput(
            question_id=uuid.uuid4(), text_value="1234567890"
        ).text_value
        == "1234567890"
    )
    with pytest.raises(ValidationError, match="1,000 characters or fewer"):
        FeedbackAnswerInput(question_id=uuid.uuid4(), text_value="a" * 1001)
    assert (
        len(
            FeedbackAnswerInput(
                question_id=uuid.uuid4(), text_value="Valid feedback " + "a" * 985
            ).text_value
            or ""
        )
        == 1000
    )

    text = question("TEXT", limit=10)
    with pytest.raises(HTTPException, match="at most 10"):
        validate_answers(
            [text],
            submission(
                uuid.uuid4(),
                [FeedbackAnswerInput(question_id=text.id, text_value="Eleven chars")],
            ),
        )


@pytest.mark.parametrize(
    "value",
    [
        "Version 2.1 fails on login!",
        "མ་ལག་འདི་ལེགས་པར་འདུག",
        "<script>alert('test')</script>",
        "' OR 1=1; please fix search",
    ],
)
def test_meaningful_unicode_and_security_payloads_are_stored_as_text(value: str):
    answer = FeedbackAnswerInput(question_id=uuid.uuid4(), text_value=value)
    assert answer.text_value == value


def test_submission_allows_optional_written_questions_to_be_skipped():
    rating = question("RATING")
    optional_text = question("TEXT", required=False, limit=100)
    assert validate_answers(
        [rating, optional_text],
        submission(
            uuid.uuid4(),
            [FeedbackAnswerInput(question_id=rating.id, rating_value=5)],
        ),
    ) == {rating.id: (5, None, None)}


def test_new_question_types_validate_config_and_answers():
    with pytest.raises(ValidationError):
        FeedbackQuestionInput(
            question_type="CHECKBOX", prompt="Choose", position=1, options=["A", "A"]
        )
    q = question("CHECKBOX")
    q.config = {"options": ["A", "B"]}
    valid = FeedbackAnswerInput(question_id=q.id, selected_options=["A", "B"])
    assert validate_answers([q], submission(uuid.uuid4(), [valid]))[q.id][2] == [
        "A",
        "B",
    ]
    for selected in (["A", "A"], ["C"]):
        with pytest.raises(HTTPException):
            validate_answers(
                [q],
                submission(
                    uuid.uuid4(),
                    [FeedbackAnswerInput(question_id=q.id, selected_options=selected)],
                ),
            )
    q.question_type = "MULTIPLE_CHOICE"
    with pytest.raises(HTTPException):
        validate_answers([q], submission(uuid.uuid4(), [valid]))
    q.question_type = "LINEAR_SCALE"
    q.config = {"scale_min": 0, "scale_max": 10}
    assert (
        validate_answers(
            [q],
            submission(
                uuid.uuid4(), [FeedbackAnswerInput(question_id=q.id, rating_value=0)]
            ),
        )[q.id][0]
        == 0
    )
    q.question_type = "RATING"
    with pytest.raises(HTTPException):
        validate_answers(
            [q],
            submission(
                uuid.uuid4(), [FeedbackAnswerInput(question_id=q.id, rating_value=0)]
            ),
        )


def test_submission_cooldown_returns_retry_after_seconds():
    now = datetime(2026, 11, 4, 12, 0, tzinfo=UTC)
    assert submission_retry_after(None, now=now) is None
    assert submission_retry_after(now - timedelta(seconds=60), now=now) is None
    assert submission_retry_after(now - timedelta(seconds=10), now=now) == 50
    assert (
        submission_retry_after(now - timedelta(seconds=59, microseconds=1), now=now)
        == 1
    )


def test_submission_rejects_client_controlled_system_fields():
    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        FeedbackSubmissionCreate.model_validate(
            {
                "form_version_id": str(uuid.uuid4()),
                "request_id": str(uuid.uuid4()),
                "answers": [
                    {
                        "question_id": str(uuid.uuid4()),
                        "text_value": "Meaningful feedback",
                    }
                ],
                "user_id": str(uuid.uuid4()),
                "status": "APPROVED",
            }
        )


def test_settings_require_unique_positions_metrics_and_valid_configuration():
    base = {
        "question_type": "RATING",
        "prompt": "Overall rating",
        "is_required": True,
        "is_active": True,
        "position": 1,
        "metric_key": "OVERALL",
    }
    valid = FeedbackSettingsSave(
        expected_version=1, questions=[FeedbackQuestionInput(**base)]
    )
    assert valid.questions[0].prompt == "Overall rating"

    with pytest.raises(ValidationError, match="positions must be unique"):
        FeedbackSettingsSave(
            expected_version=1,
            questions=[
                FeedbackQuestionInput(**base),
                FeedbackQuestionInput(
                    **{**base, "prompt": "Another rating", "metric_key": None}
                ),
            ],
        )
    with pytest.raises(ValidationError, match="character limit"):
        FeedbackQuestionInput(question_type="TEXT", prompt="Comments", position=1)
    with pytest.raises(ValidationError, match="include letters or numbers"):
        FeedbackQuestionInput(question_type="RATING", prompt="...", position=1)
    with pytest.raises(ValidationError):
        FeedbackQuestionInput(
            question_type="TEXT",
            prompt="Comments",
            position=1,
            text_limit=1001,
        )
