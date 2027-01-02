"""Feedback ratings and written answers over time."""

import uuid
from collections import Counter, defaultdict
from datetime import datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.feedback.models import FeedbackAnswer
from app.modules.feedback.repositories import feedback as repo
from app.modules.feedback.schemas.feedback import (
    ChoiceDistribution,
    FeedbackAnalytics,
    QualitativeAnswerRead,
    RatingDistribution,
    RoleComparison,
    TrendPoint,
    WrittenQuestionSummary,
)
from app.modules.feedback.services.submission_views import ROLE_LABELS, user_name


def average(values: list[int]) -> float | None:
    return round(sum(values) / len(values), 2) if values else None


def question_groups(
    active_questions: list[Any],
) -> tuple[dict[uuid.UUID, dict], dict[uuid.UUID, dict], dict[uuid.UUID, dict]]:
    rating_groups: dict[uuid.UUID, dict] = {
        question.question_key: {
            "prompt": question.prompt,
            "values": [],
            "position": question.position,
        }
        for question in active_questions
        if question.question_type == "RATING"
    }
    written_groups: dict[uuid.UUID, dict] = {
        question.question_key: {
            "prompt": question.prompt,
            "responses": 0,
            "position": question.position,
        }
        for question in active_questions
        if question.question_type in ("TEXT", "SHORT_ANSWER", "PARAGRAPH")
    }
    choice_groups: dict[uuid.UUID, dict] = {}
    for question in active_questions:
        if question.question_type in ("MULTIPLE_CHOICE", "CHECKBOX", "LINEAR_SCALE"):
            config = question.config or {}
            labels = (
                [
                    str(value)
                    for value in range(config["scale_min"], config["scale_max"] + 1)
                ]
                if question.question_type == "LINEAR_SCALE"
                else config.get("options", [])
            )
            choice_groups[question.question_key] = {
                "prompt": question.prompt,
                "position": question.position,
                "question_type": question.question_type,
                "responses": 0,
                "distribution": dict.fromkeys(labels, 0),
            }
    return choice_groups, written_groups, rating_groups


def rating_distributions(
    question_search: str | None,
    sort_order: str,
    rating_groups: dict[uuid.UUID, dict],
) -> list[RatingDistribution]:
    ratings = [
        RatingDistribution(
            question_key=key,
            prompt=value["prompt"],
            position=value["position"],
            average=average(value["values"]),
            responses=len(value["values"]),
            distribution={score: value["values"].count(score) for score in range(1, 6)},
        )
        for key, value in rating_groups.items()
    ]
    if question_search:
        needle = question_search.casefold()
        ratings = [row for row in ratings if needle in row.prompt.casefold()]
    ratings.sort(
        key=(
            (lambda row: row.responses)
            if sort_order == "responses"
            else (lambda row: rating_groups[row.question_key]["position"])
        ),
        reverse=sort_order == "responses",
    )
    return ratings


def written_summaries(
    question_search: str | None,
    written_groups: dict[uuid.UUID, dict],
) -> list[WrittenQuestionSummary]:
    written = [
        WrittenQuestionSummary(
            question_key=key,
            prompt=value["prompt"],
            position=value["position"],
            responses=value["responses"],
        )
        for key, value in written_groups.items()
        if not question_search
        or question_search.casefold() in value["prompt"].casefold()
    ]
    written.sort(key=lambda row: written_groups[row.question_key]["position"])
    return written


async def analytics(
    db: AsyncSession,
    *,
    submitted_from: datetime | None = None,
    submitted_to: datetime | None = None,
    question_search: str | None = None,
    sort_order: str = "position",
    role_code: str | None = None,
) -> FeedbackAnalytics:
    submissions = await repo.all_filtered_submissions(
        db,
        search=None,
        role_code=role_code,
        submitted_from=submitted_from,
        submitted_to=submitted_to,
    )
    published = await repo.current_form(db)
    active_questions = [
        question
        for question in (published.questions if published else [])
        if question.is_active
    ]
    metric_values: dict[str, list[int]] = defaultdict(list)
    choice_groups, written_groups, rating_groups = question_groups(active_questions)
    role_values: dict[str, list[int]] = defaultdict(list)
    role_counts: Counter[str] = Counter()
    trends: Counter[str] = Counter()
    written_respondents = 0
    for submission in submissions:
        role_counts[submission.role_code] += 1
        trends[submission.submitted_at.date().isoformat()] += 1
        all_ratings: list[int] = []
        has_written_answer = False
        for answer in submission.answers:
            choice_group = choice_groups.get(answer.question.question_key)
            if choice_group is not None:
                selected = (
                    (answer.selected_options or [])
                    if answer.question.question_type != "LINEAR_SCALE"
                    else (
                        [str(answer.rating_value)]
                        if answer.rating_value is not None
                        else []
                    )
                )
                if selected:
                    choice_group["responses"] += 1
                    for option in selected:
                        if option in choice_group["distribution"]:
                            choice_group["distribution"][option] += 1
                continue
            if answer.text_value is not None:
                has_written_answer = True
                question = answer.question
                group = written_groups.get(
                    question.question_key,
                )
                if group is not None:
                    group["responses"] += 1
                continue
            if answer.rating_value is None:
                continue
            question = answer.question
            all_ratings.append(answer.rating_value)
            if question.metric_key:
                metric_values[question.metric_key].append(answer.rating_value)
            group = rating_groups.get(
                question.question_key,
            )
            if group is not None:
                group["values"].append(answer.rating_value)
        if has_written_answer:
            written_respondents += 1
        role_values[submission.role_code].extend(all_ratings)
    ratings = rating_distributions(question_search, sort_order, rating_groups)
    written = written_summaries(question_search, written_groups)
    return FeedbackAnalytics(
        total_submissions=len(submissions),
        respondents=len({submission.user_id for submission in submissions}),
        active_questions=len(active_questions),
        written_respondents=written_respondents,
        average_overall=average(metric_values["OVERALL"]),
        average_usability=average(metric_values["USABILITY"]),
        average_features=average(metric_values["FEATURES"]),
        average_performance=average(metric_values["PERFORMANCE"]),
        ratings=ratings,
        written=written,
        choices=[
            ChoiceDistribution(question_key=key, **value)
            for key, value in choice_groups.items()
            if not question_search
            or question_search.casefold() in value["prompt"].casefold()
        ],
        roles=[
            RoleComparison(
                role_code=role,
                role_label=ROLE_LABELS[role],
                submissions=role_counts[role],
                average_rating=average(role_values[role]),
            )
            for role in ROLE_LABELS
            if role_counts[role]
        ],
        trends=[
            TrendPoint(date=date, submissions=count)
            for date, count in sorted(trends.items())
        ],
    )


def qualitative_read(answer: FeedbackAnswer) -> QualitativeAnswerRead:
    submission = answer.submission
    return QualitativeAnswerRead(
        submission_id=submission.id,
        question_key=answer.question.question_key,
        question_prompt=answer.question.prompt,
        response=answer.text_value or "",
        user_name=user_name(submission),
        role_code=submission.role_code,
        role_label=ROLE_LABELS[submission.role_code],
        submitted_at=submission.submitted_at,
    )
