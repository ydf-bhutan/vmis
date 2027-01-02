"""How a feedback submission is shown."""

from app.modules.feedback.models import FeedbackAnswer, FeedbackSubmission
from app.modules.feedback.schemas.feedback import (
    FeedbackAnswerRead,
    FeedbackSubmissionRead,
    FeedbackSubmissionSummary,
    QuestionType,
)

ROLE_LABELS = {
    "AUTHENTICATED_USER": "User",
    "VOLUNTEER": "Volunteer",
    "CLUSTER_COORDINATOR": "Cluster Coordinator",
    "DZONGKHAG_COORDINATOR": "Dzongkhag Coordinator",
}


def user_name(submission: FeedbackSubmission) -> str:
    profile = submission.user.profile
    if profile:
        parts = [profile.first_name, profile.last_name]
        joined = " ".join(part.strip() for part in parts if part and part.strip())
        if joined:
            return joined
        if profile.full_name and profile.full_name.strip():
            return profile.full_name.strip()
    return submission.user.username


def answer_read(answer: FeedbackAnswer) -> FeedbackAnswerRead:
    question = answer.question
    return FeedbackAnswerRead(
        question_id=question.id,
        question_key=question.question_key,
        question_type=QuestionType(question.question_type),
        question_prompt=question.prompt,
        position=question.position,
        rating_value=answer.rating_value,
        text_value=answer.text_value,
        selected_options=answer.selected_options,
        scale_max=(question.config or {}).get("scale_max"),
    )


def overall_rating(submission: FeedbackSubmission) -> float | None:
    values = [
        answer.rating_value
        for answer in submission.answers
        if answer.question.metric_key == "OVERALL" and answer.rating_value is not None
    ]
    return round(sum(values) / len(values), 2) if values else None


def summary(submission: FeedbackSubmission) -> FeedbackSubmissionSummary:
    written_answer = next(
        (
            answer.text_value
            for answer in sorted(
                submission.answers, key=lambda item: item.question.position
            )
            if answer.text_value
        ),
        None,
    )
    written_excerpt = (
        written_answer
        if written_answer is None or len(written_answer) <= 240
        else f"{written_answer[:237].rstrip()}…"
    )
    return FeedbackSubmissionSummary(
        id=submission.id,
        user_id=submission.user_id,
        user_name=user_name(submission),
        user_email=submission.user.email,
        role_code=submission.role_code,
        role_label=ROLE_LABELS[submission.role_code],
        form_version=submission.form_version.version,
        overall_rating=overall_rating(submission),
        written_excerpt=written_excerpt,
        submitted_at=submission.submitted_at,
    )


def detail(submission: FeedbackSubmission) -> FeedbackSubmissionRead:
    return FeedbackSubmissionRead(
        **summary(submission).model_dump(),
        answers=sorted(
            (answer_read(a) for a in submission.answers), key=lambda a: a.position
        ),
    )
