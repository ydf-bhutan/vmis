import csv
import io
import uuid
from collections import Counter, defaultdict
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException
from openpyxl import Workbook  # type: ignore[import-untyped]
from openpyxl.cell import WriteOnlyCell
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.capture import capture
from app.modules.feedback import repositories as repo
from app.modules.feedback.models import (
    FeedbackAnswer,
    FeedbackFormVersion,
    FeedbackQuestion,
    FeedbackSubmission,
)
from app.modules.feedback.schemas import (
    ChoiceDistribution,
    FeedbackAnalytics,
    FeedbackAnswerRead,
    FeedbackFormRead,
    FeedbackQuestionInput,
    FeedbackQuestionRead,
    FeedbackSettingsRead,
    FeedbackSettingsSave,
    FeedbackSubmissionCreate,
    FeedbackSubmissionRead,
    FeedbackSubmissionSummary,
    MetricKey,
    QualitativeAnswerRead,
    QuestionType,
    RatingDistribution,
    RoleComparison,
    TrendPoint,
    WrittenQuestionSummary,
)
from app.modules.onboarding.services.common import WorkflowActor, emit, lock_users

ROLE_LABELS = {
    "AUTHENTICATED_USER": "User",
    "VOLUNTEER": "Volunteer",
    "CLUSTER_COORDINATOR": "Cluster Coordinator",
    "DZONGKHAG_COORDINATOR": "Dzongkhag Coordinator",
}
METRIC_KEYS = ("OVERALL", "USABILITY", "FEATURES", "PERFORMANCE")
SUBMISSION_COOLDOWN = timedelta(seconds=60)


@asynccontextmanager
async def write(db: AsyncSession):
    try:
        yield
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            409, "Feedback data conflicts with a concurrent change"
        ) from exc
    except BaseException:
        await db.rollback()
        raise


def question_read(
    question: FeedbackQuestion, *, answered_keys: set[uuid.UUID] | None = None
) -> FeedbackQuestionRead:
    return FeedbackQuestionRead(
        id=question.id,
        question_key=question.question_key,
        question_type=QuestionType(question.question_type),
        prompt=question.prompt,
        is_required=question.is_required,
        is_active=question.is_active,
        position=question.position,
        text_limit=effective_text_limit(question),
        metric_key=MetricKey(question.metric_key) if question.metric_key else None,
        **(question.config or {}),
        has_answers=(
            question.question_key in answered_keys
            if answered_keys is not None
            else False
        ),
    )


async def current_form(db: AsyncSession, user_id: uuid.UUID) -> FeedbackFormRead:
    form = await repo.current_form(db)
    if form is None:
        raise HTTPException(503, "No feedback form has been published")
    questions = [question_read(q) for q in form.questions if q.is_active]
    if not questions:
        raise HTTPException(503, "The published feedback form has no active questions")
    return FeedbackFormRead(
        id=form.id,
        version=form.version,
        published_at=form.published_at,
        questions=questions,
        has_submitted=await repo.has_submission(db, user_id, form.id),
    )


def submitter_role(actor: WorkflowActor) -> str:
    for role in ("DZONGKHAG_COORDINATOR", "CLUSTER_COORDINATOR"):
        if role in actor.roles:
            return role
    return "VOLUNTEER" if actor.volunteer_enrolled else "AUTHENTICATED_USER"


def submission_retry_after(
    latest_submission_at: datetime | None, *, now: datetime | None = None
) -> int | None:
    if latest_submission_at is None:
        return None
    current = now or datetime.now(UTC)
    remaining = SUBMISSION_COOLDOWN - (current - latest_submission_at)
    seconds = remaining.total_seconds()
    if seconds <= 0:
        return None
    return max(1, int(seconds) + (not seconds.is_integer()))


def validate_answers(
    questions: list[FeedbackQuestion], data: FeedbackSubmissionCreate
) -> dict[uuid.UUID, tuple[int | None, str | None, list[str] | None]]:
    question_map = {
        question.id: question for question in questions if question.is_active
    }
    answers: dict[uuid.UUID, tuple[int | None, str | None, list[str] | None]] = {}
    for item in data.answers:
        if item.question_id in answers:
            raise HTTPException(422, "Each feedback question may be answered only once")
        question = question_map.get(item.question_id)
        if question is None:
            raise HTTPException(422, "An answer references an unavailable question")
        if question.question_type in ("RATING", "LINEAR_SCALE"):
            config = getattr(question, "config", None) or {}
            low, high = (
                (1, 5)
                if question.question_type == "RATING"
                else (config["scale_min"], config["scale_max"])
            )
            if item.rating_value is None or not low <= item.rating_value <= high:
                raise HTTPException(
                    422, f"{question.prompt} requires a value from {low} to {high}"
                )
        elif question.question_type in ("MULTIPLE_CHOICE", "CHECKBOX"):
            options = (question.config or {}).get("options", [])
            selected = item.selected_options
            if (
                not selected
                or len(selected) != len(set(selected))
                or any(option not in options for option in selected)
                or (question.question_type == "MULTIPLE_CHOICE" and len(selected) != 1)
            ):
                raise HTTPException(422, f"{question.prompt} requires valid choices")
        else:
            if item.text_value is None or item.rating_value is not None:
                raise HTTPException(422, f"{question.prompt} requires a written answer")
            limit = min(question.text_limit or 1000, 1000)
            if len(item.text_value) > limit:
                raise HTTPException(
                    422,
                    f"{question.prompt} must be at most {limit} characters",
                )
        answers[question.id] = (
            item.rating_value,
            item.text_value,
            item.selected_options,
        )
    missing = [
        question.prompt
        for question in question_map.values()
        if question.is_required and question.id not in answers
    ]
    if missing:
        raise HTTPException(422, f"Required feedback is missing: {', '.join(missing)}")
    return answers


async def submit(
    db: AsyncSession, actor: WorkflowActor, data: FeedbackSubmissionCreate
) -> FeedbackSubmission:
    role_code = submitter_role(actor)
    duplicate = await repo.submission_by_request(db, actor.user_id, data.request_id)
    if duplicate is not None:
        return duplicate
    async with write(db):
        await lock_users(db, actor.user_id)
        form = await repo.current_form(db, lock=True)
        if form is None:
            raise HTTPException(503, "No feedback form has been published")
        if form.id != data.form_version_id:
            raise HTTPException(
                409,
                "This feedback form has changed. Reload the page and review the latest questions.",
            )
        duplicate = await repo.submission_by_request(db, actor.user_id, data.request_id)
        if duplicate is not None:
            return duplicate
        retry_after = submission_retry_after(
            await repo.latest_submission_at(db, actor.user_id)
        )
        if retry_after is not None:
            raise HTTPException(
                429,
                "Please wait before submitting feedback again.",
                headers={"Retry-After": str(retry_after)},
            )
        values = validate_answers(form.questions, data)
        submission = FeedbackSubmission(
            user_id=actor.user_id,
            form_version_id=form.id,
            role_code=role_code,
            request_id=data.request_id,
        )
        db.add(submission)
        await db.flush()
        for question_id, (rating, text, selected_options) in values.items():
            db.add(
                FeedbackAnswer(
                    submission_id=submission.id,
                    question_id=question_id,
                    form_version_id=submission.form_version_id,
                    rating_value=rating,
                    text_value=text,
                    selected_options=selected_options,
                )
            )
        await emit(
            db,
            actor,
            "feedback_submission",
            submission.id,
            "submitted",
            data={"form_version": form.version, "role_code": role_code},
            recorder=capture,
        )
        identifier = submission.id
    result = await repo.get_submission(db, identifier)
    assert result is not None
    return result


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


async def settings(db: AsyncSession) -> FeedbackSettingsRead:
    published = await repo.current_form(db)
    if published is None:
        raise HTTPException(503, "No feedback form has been published")
    draft = await repo.draft_form(db)
    editable = draft or published
    answered_keys = await repo.answered_question_keys(db)
    return FeedbackSettingsRead(
        published_version=published.version,
        editable_version=editable.version,
        has_unpublished_changes=draft is not None,
        published_at=published.published_at,
        questions=[
            question_read(q, answered_keys=answered_keys) for q in editable.questions
        ],
    )


def new_question(form_id: uuid.UUID, item: FeedbackQuestionInput) -> FeedbackQuestion:
    return FeedbackQuestion(
        form_version_id=form_id,
        question_key=item.question_key or uuid.uuid4(),
        question_type=item.question_type.value,
        prompt=item.prompt,
        is_required=item.is_required,
        is_active=item.is_active,
        position=item.position,
        text_limit=item.text_limit,
        metric_key=item.metric_key.value if item.metric_key else None,
        config={
            key: value
            for key, value in {
                "rating_style": item.rating_style,
                "options": item.options,
                "scale_min": item.scale_min,
                "scale_max": item.scale_max,
                "scale_min_label": item.scale_min_label,
                "scale_max_label": item.scale_max_label,
            }.items()
            if value is not None and value != []
        },
    )


def effective_text_limit(question: FeedbackQuestion) -> int | None:
    """Older text questions may store a higher limit than the form allows."""
    if question.question_type not in ("TEXT", "SHORT_ANSWER", "PARAGRAPH"):
        return None
    return min(question.text_limit or 1000, 1000)


def question_state(question: FeedbackQuestion) -> tuple:
    return (
        question.question_type,
        question.prompt,
        question.is_required,
        question.is_active,
        question.position,
        effective_text_limit(question),
        question.metric_key,
        question.config or {},
    )


def question_changes(
    current: list[FeedbackQuestion], items: list[FeedbackQuestionInput]
) -> dict[str, int]:
    """Count edits for the audit history; question wording stays in the form."""
    before = {q.question_key: question_state(q) for q in current}
    after = [new_question(uuid.uuid4(), item) for item in items]
    keys = {q.question_key for q in after}
    return {
        "questions_added": len(keys - before.keys()),
        "questions_edited": sum(
            before[q.question_key] != question_state(q)
            for q in after
            if q.question_key in before
        ),
        "questions_removed": len(before.keys() - keys),
    }


async def save_settings(
    db: AsyncSession,
    actor: WorkflowActor,
    data: FeedbackSettingsSave,
) -> FeedbackSettingsRead:
    actor.require("feedback.settings.manage")
    async with write(db):
        published = await repo.current_form(db, lock=True)
        draft = await repo.draft_form(db, lock=True)
        if published is None:
            raise HTTPException(503, "No feedback form has been published")
        editable = draft or published
        if editable.version != data.expected_version:
            raise HTTPException(
                409, "Feedback settings changed. Reload before saving again."
            )
        edits = question_changes(editable.questions, data.questions)
        if draft is not None and not any(edits.values()):
            return await settings(db)
        if draft is None:
            maximum = (
                await db.scalar(select(func.max(FeedbackFormVersion.version))) or 0
            )
            draft = FeedbackFormVersion(version=maximum + 1, status="DRAFT")
            db.add(draft)
            await db.flush()
        else:
            await db.execute(
                delete(FeedbackQuestion).where(
                    FeedbackQuestion.form_version_id == draft.id
                )
            )
            await db.flush()
        answered_keys = await repo.answered_question_keys(db)
        published_by_key = {
            question.question_key: question for question in published.questions
        }
        for item in data.questions:
            question = new_question(draft.id, item)
            previous = (
                published_by_key.get(item.question_key) if item.question_key else None
            )
            semantic_change = previous is not None and (
                previous.prompt != item.prompt
                or previous.question_type != item.question_type.value
                or previous.metric_key
                != (item.metric_key.value if item.metric_key else None)
                or {
                    key: value
                    for key, value in (previous.config or {}).items()
                    if key != "rating_style"
                }
                != {
                    key: value
                    for key, value in (question.config or {}).items()
                    if key != "rating_style"
                }
            )
            if (
                previous is not None
                and previous.question_key in answered_keys
                and semantic_change
            ):
                question.question_key = uuid.uuid4()
            db.add(question)
        await emit(
            db,
            actor,
            "feedback_settings",
            draft.id,
            "saved",
            data={"version": draft.version, "question_count": len(data.questions)},
            recorder=capture,
            audit_changes=edits,
        )
    return await settings(db)


async def publish_settings(
    db: AsyncSession, actor: WorkflowActor, expected_version: int
) -> FeedbackSettingsRead:
    actor.require("feedback.settings.manage")
    async with write(db):
        published = await repo.current_form(db, lock=True)
        draft = await repo.draft_form(db, lock=True)
        if draft is None:
            raise HTTPException(409, "There are no unpublished feedback changes")
        if draft.version != expected_version:
            raise HTTPException(
                409, "Feedback settings changed. Reload before publishing."
            )
        if not any(question.is_active for question in draft.questions):
            raise HTTPException(
                422, "At least one active feedback question is required"
            )
        if published:
            published.status = "ARCHIVED"
            await db.flush()
        draft.status = "PUBLISHED"
        draft.published_at = datetime.now(UTC)
        draft.published_by_user_id = actor.user_id
        await emit(
            db,
            actor,
            "feedback_settings",
            draft.id,
            "published",
            data={"version": draft.version},
            recorder=capture,
            audit_changes={"question_count": len(draft.questions)},
        )
    return await settings(db)


def average(values: list[int]) -> float | None:
    return round(sum(values) / len(values), 2) if values else None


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


async def delete_submission(
    db: AsyncSession,
    actor: WorkflowActor,
    identifier: uuid.UUID,
    *,
    owner_only: bool,
) -> None:
    if not owner_only:
        actor.require("feedback.delete")
    async with write(db):
        row = await repo.get_submission_for_delete(
            db, identifier, user_id=actor.user_id if owner_only else None
        )
        if row is None:
            raise HTTPException(404, "Feedback submission not found")
        await emit(
            db,
            actor,
            "feedback_submission",
            identifier,
            "deleted_by_owner" if owner_only else "deleted_by_administrator",
            recorder=capture,
            audit_changes={"role_code": row.role_code},
        )
        await db.delete(row)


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


def export_table(
    submissions: list[FeedbackSubmission],
    view: str,
    *,
    search: str | None = None,
) -> tuple[list[str], list[list[object]]]:
    needle = search.casefold() if search else None
    if view == "summary":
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
        for (key, prompt), values in sorted(
            groups.items(), key=lambda item: item[0][1]
        ):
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
    if view == "question":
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
        rows = []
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
    rows = []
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
