import csv
import io
import uuid
from collections import Counter, defaultdict
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException
from openpyxl import Workbook  # type: ignore[import-untyped]
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.feedback import repositories as repo
from app.modules.feedback.models import (
    FeedbackAnswer,
    FeedbackFormVersion,
    FeedbackQuestion,
    FeedbackSubmission,
)
from app.modules.feedback.schemas import (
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


def question_read(question: FeedbackQuestion) -> FeedbackQuestionRead:
    return FeedbackQuestionRead(
        id=question.id,
        question_key=question.question_key,
        question_type=QuestionType(question.question_type),
        prompt=question.prompt,
        is_required=question.is_required,
        is_active=question.is_active,
        position=question.position,
        text_limit=(
            min(question.text_limit or 1000, 1000)
            if question.question_type == "TEXT"
            else None
        ),
        metric_key=MetricKey(question.metric_key) if question.metric_key else None,
    )


async def current_form(db: AsyncSession) -> FeedbackFormRead:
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
    )


def submitter_role(actor: WorkflowActor) -> str:
    for role in ("DZONGKHAG_COORDINATOR", "CLUSTER_COORDINATOR", "VOLUNTEER"):
        if role in actor.roles:
            return role
    return "AUTHENTICATED_USER"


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
) -> dict[uuid.UUID, tuple[int | None, str | None]]:
    question_map = {
        question.id: question for question in questions if question.is_active
    }
    answers: dict[uuid.UUID, tuple[int | None, str | None]] = {}
    for item in data.answers:
        if item.question_id in answers:
            raise HTTPException(422, "Each feedback question may be answered only once")
        question = question_map.get(item.question_id)
        if question is None:
            raise HTTPException(422, "An answer references an unavailable question")
        if question.question_type == "RATING":
            if item.rating_value is None or item.text_value is not None:
                raise HTTPException(
                    422, f"{question.prompt} requires a rating from 1 to 5"
                )
        else:
            if item.text_value is None or item.rating_value is not None:
                raise HTTPException(422, f"{question.prompt} requires a written answer")
            limit = min(question.text_limit or 1000, 1000)
            if len(item.text_value) > limit:
                raise HTTPException(
                    422,
                    f"{question.prompt} must be at most {limit} characters",
                )
        answers[question.id] = (item.rating_value, item.text_value)
    missing = [
        question.prompt
        for question in question_map.values()
        if question.is_required and question.id not in answers
    ]
    if missing:
        raise HTTPException(422, f"Required feedback is missing: {', '.join(missing)}")
    if any(
        question.question_type == "TEXT" for question in question_map.values()
    ) and not any(text is not None for _, text in answers.values()):
        raise HTTPException(422, "Provide at least one written feedback response")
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
        for question_id, (rating, text) in values.items():
            db.add(
                FeedbackAnswer(
                    submission_id=submission.id,
                    question_id=question_id,
                    rating_value=rating,
                    text_value=text,
                )
            )
        await emit(
            db,
            actor,
            "feedback_submission",
            submission.id,
            "submitted",
            data={"form_version": form.version, "role_code": role_code},
        )
        identifier = submission.id
    result = await repo.get_submission(db, identifier)
    assert result is not None
    return result


def user_name(submission: FeedbackSubmission) -> str:
    profile = submission.user.profile
    if profile:
        parts = [profile.first_name, profile.middle_name, profile.last_name]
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
    )


def overall_rating(submission: FeedbackSubmission) -> float | None:
    values = [
        answer.rating_value
        for answer in submission.answers
        if answer.question.metric_key == "OVERALL" and answer.rating_value is not None
    ]
    return round(sum(values) / len(values), 2) if values else None


def summary(submission: FeedbackSubmission) -> FeedbackSubmissionSummary:
    return FeedbackSubmissionSummary(
        id=submission.id,
        user_id=submission.user_id,
        user_name=user_name(submission),
        user_email=submission.user.email,
        role_code=submission.role_code,
        role_label=ROLE_LABELS[submission.role_code],
        form_version=submission.form_version.version,
        overall_rating=overall_rating(submission),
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
    return FeedbackSettingsRead(
        published_version=published.version,
        editable_version=editable.version,
        has_unpublished_changes=draft is not None,
        published_at=published.published_at,
        questions=[question_read(q) for q in editable.questions],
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
    )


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
        for item in data.questions:
            db.add(new_question(draft.id, item))
        await emit(
            db,
            actor,
            "feedback_settings",
            draft.id,
            "saved",
            data={"version": draft.version, "question_count": len(data.questions)},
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
        )
    return await settings(db)


def average(values: list[int]) -> float | None:
    return round(sum(values) / len(values), 2) if values else None


async def analytics(db: AsyncSession) -> FeedbackAnalytics:
    submissions = await repo.all_submissions(db)
    metric_values: dict[str, list[int]] = defaultdict(list)
    rating_groups: dict[uuid.UUID, dict] = {}
    written_groups: dict[uuid.UUID, dict] = {}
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
            if answer.text_value is not None:
                has_written_answer = True
                question = answer.question
                group = written_groups.setdefault(
                    question.question_key,
                    {"prompt": question.prompt, "responses": 0},
                )
                group["prompt"] = question.prompt
                group["responses"] += 1
                continue
            if answer.rating_value is None:
                continue
            question = answer.question
            all_ratings.append(answer.rating_value)
            if question.metric_key:
                metric_values[question.metric_key].append(answer.rating_value)
            group = rating_groups.setdefault(
                question.question_key,
                {"prompt": question.prompt, "values": []},
            )
            group["prompt"] = question.prompt
            group["values"].append(answer.rating_value)
        if has_written_answer:
            written_respondents += 1
        role_values[submission.role_code].extend(all_ratings)
    ratings = [
        RatingDistribution(
            question_key=key,
            prompt=value["prompt"],
            average=average(value["values"]),
            responses=len(value["values"]),
            distribution={score: value["values"].count(score) for score in range(1, 6)},
        )
        for key, value in rating_groups.items()
    ]
    ratings.sort(key=lambda row: row.prompt)
    return FeedbackAnalytics(
        total_submissions=len(submissions),
        written_respondents=written_respondents,
        average_overall=average(metric_values["OVERALL"]),
        average_usability=average(metric_values["USABILITY"]),
        average_features=average(metric_values["FEATURES"]),
        average_performance=average(metric_values["PERFORMANCE"]),
        ratings=ratings,
        written=sorted(
            [
                WrittenQuestionSummary(
                    question_key=key,
                    prompt=value["prompt"],
                    responses=value["responses"],
                )
                for key, value in written_groups.items()
            ],
            key=lambda row: row.prompt,
        ),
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
                answer.rating_value or "",
                answer.text_value or "",
            ]
            yield [
                spreadsheet_safe(value) if isinstance(value, str) else value
                for value in row
            ]


def spreadsheet_safe(value: str) -> str:
    if value.startswith(("=", "+", "-", "@", "\t", "\r")):
        return f"'{value}"
    return value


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
