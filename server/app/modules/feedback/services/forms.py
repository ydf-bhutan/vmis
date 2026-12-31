"""The feedback form and its versions."""

import uuid
from contextlib import asynccontextmanager
from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.services.capture import capture
from app.modules.feedback.models import FeedbackFormVersion, FeedbackQuestion
from app.modules.feedback.repositories import feedback as repo
from app.modules.feedback.schemas.feedback import (
    FeedbackFormRead,
    FeedbackQuestionInput,
    FeedbackQuestionRead,
    FeedbackSettingsRead,
    FeedbackSettingsSave,
    MetricKey,
    QuestionType,
)
from app.modules.onboarding.services.common import WorkflowActor, emit

METRIC_KEYS = ("OVERALL", "USABILITY", "FEATURES", "PERFORMANCE")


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
