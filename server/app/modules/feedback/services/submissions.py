"""Sending, limiting and removing feedback."""

import uuid
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.services.capture import capture
from app.modules.feedback.models import (
    FeedbackAnswer,
    FeedbackQuestion,
    FeedbackSubmission,
)
from app.modules.feedback.repositories import feedback as repo
from app.modules.feedback.schemas.feedback import FeedbackSubmissionCreate
from app.modules.feedback.services.forms import write
from app.modules.onboarding.services.common import WorkflowActor, emit, lock_users

SUBMISSION_COOLDOWN = timedelta(seconds=60)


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
