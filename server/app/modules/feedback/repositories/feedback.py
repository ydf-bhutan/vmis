import uuid
from datetime import datetime
from typing import Literal

from sqlalchemy import String, asc, desc, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.feedback.models import (
    FeedbackAnswer,
    FeedbackFormVersion,
    FeedbackQuestion,
    FeedbackSubmission,
)
from app.modules.users.models import User, UserProfile
from app.shared import PaginationMeta, PaginationParams, paginate_statement


def submission_eager(statement):
    return statement.options(
        selectinload(FeedbackSubmission.user).selectinload(User.profile),
        selectinload(FeedbackSubmission.form_version),
        selectinload(FeedbackSubmission.answers).selectinload(FeedbackAnswer.question),
    )


async def has_submission(
    db: AsyncSession, user_id: uuid.UUID, form_version_id: uuid.UUID
) -> bool:
    statement = select(FeedbackSubmission.id).where(
        FeedbackSubmission.user_id == user_id,
        FeedbackSubmission.form_version_id == form_version_id,
    )
    return bool(await db.scalar(select(statement.exists())))


async def current_form(db: AsyncSession, *, lock: bool = False):
    statement = (
        select(FeedbackFormVersion)
        .options(selectinload(FeedbackFormVersion.questions))
        .where(FeedbackFormVersion.status == "PUBLISHED")
    )
    if lock:
        statement = statement.with_for_update()
    return await db.scalar(statement.execution_options(populate_existing=True))


async def draft_form(db: AsyncSession, *, lock: bool = False):
    statement = (
        select(FeedbackFormVersion)
        .options(selectinload(FeedbackFormVersion.questions))
        .where(FeedbackFormVersion.status == "DRAFT")
    )
    if lock:
        statement = statement.with_for_update()
    return await db.scalar(statement.execution_options(populate_existing=True))


async def submission_by_request(
    db: AsyncSession, user_id: uuid.UUID, request_id: uuid.UUID
):
    return await db.scalar(
        submission_eager(select(FeedbackSubmission)).where(
            FeedbackSubmission.user_id == user_id,
            FeedbackSubmission.request_id == request_id,
        )
    )


async def get_submission(db: AsyncSession, identifier: uuid.UUID):
    return await db.scalar(
        submission_eager(select(FeedbackSubmission)).where(
            FeedbackSubmission.id == identifier
        )
    )


async def get_user_submission(
    db: AsyncSession, user_id: uuid.UUID, identifier: uuid.UUID
):
    return await db.scalar(
        submission_eager(select(FeedbackSubmission)).where(
            FeedbackSubmission.id == identifier,
            FeedbackSubmission.user_id == user_id,
        )
    )


async def latest_submission_at(db: AsyncSession, user_id: uuid.UUID) -> datetime | None:
    return await db.scalar(
        select(func.max(FeedbackSubmission.submitted_at)).where(
            FeedbackSubmission.user_id == user_id
        )
    )


async def list_user_submissions(
    db: AsyncSession,
    pagination: PaginationParams,
    user_id: uuid.UUID,
) -> tuple[list[FeedbackSubmission], PaginationMeta]:
    statement = (
        select(FeedbackSubmission)
        .where(FeedbackSubmission.user_id == user_id)
        .order_by(desc(FeedbackSubmission.submitted_at), desc(FeedbackSubmission.id))
    )
    return await paginate_statement(db, submission_eager(statement), pagination)


def filtered_submissions(
    *,
    search: str | None,
    role_code: str | None,
    submitted_from: datetime | None,
    submitted_to: datetime | None,
):
    statement = (
        select(FeedbackSubmission)
        .join(User, User.id == FeedbackSubmission.user_id)
        .outerjoin(UserProfile, UserProfile.user_id == User.id)
    )
    if search:
        escaped = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        pattern = f"%{escaped}%"
        statement = statement.where(
            or_(
                User.email.ilike(pattern, escape="\\"),
                User.username.ilike(pattern, escape="\\"),
                UserProfile.full_name.ilike(pattern, escape="\\"),
                UserProfile.first_name.ilike(pattern, escape="\\"),
                UserProfile.last_name.ilike(pattern, escape="\\"),
                func.cast(FeedbackSubmission.id, String).ilike(pattern, escape="\\"),
            )
        )
    if role_code:
        statement = statement.where(FeedbackSubmission.role_code == role_code)
    if submitted_from:
        statement = statement.where(FeedbackSubmission.submitted_at >= submitted_from)
    if submitted_to:
        statement = statement.where(FeedbackSubmission.submitted_at <= submitted_to)
    return statement


async def list_submissions(
    db: AsyncSession,
    pagination: PaginationParams,
    *,
    search: str | None,
    role_code: str | None,
    submitted_from: datetime | None,
    submitted_to: datetime | None,
    sort_by: Literal["submitted_at", "user_name", "overall_rating"],
    sort_order: Literal["asc", "desc"],
) -> tuple[list[FeedbackSubmission], PaginationMeta]:
    statement = filtered_submissions(
        search=search,
        role_code=role_code,
        submitted_from=submitted_from,
        submitted_to=submitted_to,
    )
    direction = asc if sort_order == "asc" else desc
    if sort_by == "user_name":
        statement = statement.order_by(
            direction(func.coalesce(UserProfile.full_name, User.username)),
            desc(FeedbackSubmission.id),
        )
    elif sort_by == "overall_rating":
        overall = (
            select(FeedbackAnswer.rating_value)
            .join(FeedbackQuestion, FeedbackQuestion.id == FeedbackAnswer.question_id)
            .where(
                FeedbackAnswer.submission_id == FeedbackSubmission.id,
                FeedbackQuestion.metric_key == "OVERALL",
            )
            .scalar_subquery()
        )
        statement = statement.order_by(
            direction(overall).nulls_last(), desc(FeedbackSubmission.id)
        )
    else:
        statement = statement.order_by(
            direction(FeedbackSubmission.submitted_at), desc(FeedbackSubmission.id)
        )
    rows, meta = await paginate_statement(db, submission_eager(statement), pagination)
    return rows, meta


async def all_filtered_submissions(
    db: AsyncSession, *, limit: int | None = None, **filters
):
    statement = filtered_submissions(**filters).order_by(
        desc(FeedbackSubmission.submitted_at), desc(FeedbackSubmission.id)
    )
    if limit is not None:
        statement = statement.limit(limit)
    return list((await db.scalars(submission_eager(statement))).unique().all())


async def all_submissions(db: AsyncSession):
    return list(
        (
            await db.scalars(
                submission_eager(
                    select(FeedbackSubmission).order_by(FeedbackSubmission.submitted_at)
                )
            )
        )
        .unique()
        .all()
    )


async def answered_question_keys(db: AsyncSession) -> set[uuid.UUID]:
    rows = await db.scalars(
        select(FeedbackQuestion.question_key)
        .join(FeedbackAnswer, FeedbackAnswer.question_id == FeedbackQuestion.id)
        .distinct()
    )
    return set(rows.all())


async def get_submission_for_delete(
    db: AsyncSession,
    identifier: uuid.UUID,
    *,
    user_id: uuid.UUID | None = None,
):
    statement = select(FeedbackSubmission).where(FeedbackSubmission.id == identifier)
    if user_id is not None:
        statement = statement.where(FeedbackSubmission.user_id == user_id)
    return await db.scalar(statement.with_for_update())


async def list_qualitative(
    db: AsyncSession,
    pagination: PaginationParams,
    *,
    search: str | None,
    role_code: str | None,
    question_key: uuid.UUID | None,
    submitted_from: datetime | None,
    submitted_to: datetime | None,
    sort_order: Literal["asc", "desc"],
):
    statement = (
        select(FeedbackAnswer)
        .options(
            selectinload(FeedbackAnswer.question),
            selectinload(FeedbackAnswer.submission)
            .selectinload(FeedbackSubmission.user)
            .selectinload(User.profile),
        )
        .join(FeedbackSubmission, FeedbackSubmission.id == FeedbackAnswer.submission_id)
        .join(FeedbackQuestion, FeedbackQuestion.id == FeedbackAnswer.question_id)
        .where(FeedbackAnswer.text_value.is_not(None))
    )
    if search:
        escaped = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        pattern = f"%{escaped}%"
        statement = statement.where(
            or_(
                FeedbackAnswer.text_value.ilike(pattern, escape="\\"),
                FeedbackQuestion.prompt.ilike(pattern, escape="\\"),
            )
        )
    if role_code:
        statement = statement.where(FeedbackSubmission.role_code == role_code)
    if question_key:
        statement = statement.where(FeedbackQuestion.question_key == question_key)
    if submitted_from:
        statement = statement.where(FeedbackSubmission.submitted_at >= submitted_from)
    if submitted_to:
        statement = statement.where(FeedbackSubmission.submitted_at <= submitted_to)
    direction = asc if sort_order == "asc" else desc
    statement = statement.order_by(
        direction(FeedbackSubmission.submitted_at), direction(FeedbackAnswer.id)
    )
    return await paginate_statement(db, statement, pagination)
