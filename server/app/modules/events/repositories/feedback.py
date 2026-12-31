import uuid
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.events.models import Event, EventFeedback, EventRegistration
from app.modules.users.models import User, UserProfile
from app.shared import PaginationParams, paginate_statement
from app.shared.responses import paginate_mappings


async def get_event_feedback(
    db: AsyncSession, event_id: uuid.UUID, user_id: uuid.UUID, *, lock: bool = False
):
    query = select(EventFeedback).where(
        EventFeedback.event_id == event_id,
        EventFeedback.volunteer_user_id == user_id,
    )
    if lock:
        query = query.with_for_update()
    return await db.scalar(
        query.options(selectinload(EventFeedback.volunteer).selectinload(User.profile))
    )


def _event_feedback_statement(
    event_id: uuid.UUID,
    *,
    search: str | None = None,
    rating: int | None = None,
    has_comment: bool = False,
    sort_by: str = "newest",
    rating_question_id: uuid.UUID | None = None,
    question_id: uuid.UUID | None = None,
    answer_search: str | None = None,
):
    query = (
        select(EventFeedback)
        .join(User, User.id == EventFeedback.volunteer_user_id)
        .outerjoin(UserProfile, UserProfile.user_id == User.id)
        .where(EventFeedback.event_id == event_id, User.deleted_at.is_(None))
    )
    if search and search.strip():
        term = search.strip()
        query = query.where(
            or_(
                User.email.icontains(term, autoescape=True),
                UserProfile.full_name.icontains(term, autoescape=True),
                EventFeedback.content.icontains(term, autoescape=True),
            )
        )
    if question_id is not None:
        answer = EventFeedback.custom_answers[str(question_id)].as_string()
        query = query.where(answer.is_not(None))
        if answer_search and answer_search.strip():
            query = query.where(
                answer.icontains(answer_search.strip(), autoescape=True)
            )
    rating_value = (
        EventFeedback.custom_answers[str(rating_question_id)].as_integer()
        if rating_question_id
        else EventFeedback.overall_rating
    )
    if rating is not None:
        query = query.where(rating_value == rating)
    if has_comment:
        query = query.where(
            EventFeedback.content.is_not(None),
            func.length(func.trim(EventFeedback.content)) > 0,
        )
    if sort_by == "oldest":
        query = query.order_by(EventFeedback.submitted_at.asc(), EventFeedback.id)
    elif sort_by == "lowest_rating":
        query = query.order_by(
            rating_value.asc().nulls_last(),
            EventFeedback.submitted_at.desc(),
            EventFeedback.id,
        )
    elif sort_by == "highest_rating":
        query = query.order_by(
            rating_value.desc().nulls_last(),
            EventFeedback.submitted_at.desc(),
            EventFeedback.id,
        )
    else:
        query = query.order_by(EventFeedback.submitted_at.desc(), EventFeedback.id)
    return query


async def list_event_feedback(
    db: AsyncSession, event_id: uuid.UUID, pagination: PaginationParams, **filters: Any
):
    query = _event_feedback_statement(event_id, **filters).options(
        selectinload(EventFeedback.volunteer).selectinload(User.profile)
    )
    return await paginate_statement(db, query, pagination)


async def list_event_feedback_answers(
    db: AsyncSession,
    event_id: uuid.UUID,
    pagination: PaginationParams,
    *,
    question_id: uuid.UUID,
    answer_search: str | None,
    sort_by: str,
):
    answer = EventFeedback.custom_answers[str(question_id)].as_string()
    query = _event_feedback_statement(
        event_id, question_id=question_id, answer_search=answer_search, sort_by=sort_by
    ).with_only_columns(
        EventFeedback.id.label("id"),
        answer.label("answer"),
        EventFeedback.submitted_at.label("submitted_at"),
    )
    query = query.where(
        func.jsonb_typeof(EventFeedback.custom_answers[str(question_id)]) == "string",
        func.length(func.trim(answer)) > 0,
    )
    return await paginate_mappings(db, query, pagination)


async def summarize_event_feedback(
    db: AsyncSession,
    event_id: uuid.UUID,
    question_configs: Mapping[str, tuple[str, list[str], int]],
):
    total = await db.scalar(
        select(func.count(EventFeedback.id))
        .join(User, User.id == EventFeedback.volunteer_user_id)
        .where(EventFeedback.event_id == event_id, User.deleted_at.is_(None))
    )
    questions: dict[str, dict[str, Any]] = {
        question_id: {
            "answered_count": 0,
            "text_answers": [],
            "option_counts": {
                option: 0
                for option in (
                    [str(value) for value in range(1, rating_max + 1)]
                    if response_type == "RATING"
                    else ["Yes", "No"]
                    if response_type == "YES_NO"
                    else options
                    if response_type in {"SINGLE_CHOICE", "MULTIPLE_CHOICE"}
                    else []
                )
            },
        }
        for question_id, (
            response_type,
            options,
            rating_max,
        ) in question_configs.items()
    }
    answer_rows = await db.execute(
        select(EventFeedback.custom_answers)
        .join(User, User.id == EventFeedback.volunteer_user_id)
        .where(EventFeedback.event_id == event_id, User.deleted_at.is_(None))
        .order_by(EventFeedback.submitted_at.desc(), EventFeedback.id)
    )
    for custom_answers in answer_rows.scalars():
        if not isinstance(custom_answers, dict):
            continue
        for question_id, (
            response_type,
            options,
            rating_max,
        ) in question_configs.items():
            value = custom_answers.get(question_id)
            summary = questions[question_id]
            option_counts = summary["option_counts"]
            if response_type == "RATING":
                if (
                    isinstance(value, int)
                    and not isinstance(value, bool)
                    and 1 <= value <= rating_max
                ):
                    summary["answered_count"] += 1
                    option_counts[str(value)] += 1
            elif response_type == "YES_NO":
                if isinstance(value, bool):
                    summary["answered_count"] += 1
                    option_counts["Yes" if value else "No"] += 1
            elif response_type == "SINGLE_CHOICE":
                if isinstance(value, str) and value in options:
                    summary["answered_count"] += 1
                    option_counts[value] += 1
            elif response_type == "MULTIPLE_CHOICE":
                selected = (
                    set(value).intersection(options)
                    if isinstance(value, list)
                    and all(isinstance(option, str) for option in value)
                    else set()
                )
                if selected:
                    summary["answered_count"] += 1
                    for option in selected:
                        option_counts[option] += 1
            elif isinstance(value, str) and value.strip():
                summary["answered_count"] += 1
                if len(summary["text_answers"]) < 100:
                    summary["text_answers"].append(value.strip())

    ratings: dict[str, dict[str, object]] = {}
    for question_id, (response_type, _, rating_max) in question_configs.items():
        if response_type != "RATING":
            continue
        distribution = [
            questions[question_id]["option_counts"][str(value)]
            for value in range(1, rating_max + 1)
        ]
        sample_size = sum(distribution)
        average = (
            sum(count * value for value, count in enumerate(distribution, start=1))
            / sample_size
            if sample_size
            else None
        )
        ratings[question_id] = {
            "average": round(average, 2) if average is not None else None,
            "distribution": distribution,
        }
    return {
        "total_responses": int(total or 0),
        "ratings": ratings,
        "questions": questions,
    }


async def list_all_event_feedback(
    db: AsyncSession, event_id: uuid.UUID, **filters: Any
):
    query = _event_feedback_statement(event_id, **filters).options(
        selectinload(EventFeedback.volunteer).selectinload(User.profile)
    )
    result = await db.execute(query)
    return result.scalars().unique().all()


async def list_my_feedback_events(
    db: AsyncSession, user_id: uuid.UUID, pagination: PaginationParams
):
    query = (
        select(EventRegistration)
        .join(Event, Event.id == EventRegistration.event_id)
        .where(
            EventRegistration.volunteer_user_id == user_id,
            EventRegistration.status == "REGISTERED",
            EventRegistration.attendance_status == "PRESENT",
            EventRegistration.attendance_review_required.is_(False),
            Event.cancelled_at.is_(None),
            or_(
                EventRegistration.attendance_review_resolved.is_(True),
                (~Event.sessions.any()) & EventRegistration.check_out_at.is_not(None),
            ),
            or_(
                Event.status.in_(("COMPLETED", "ARCHIVED")),
                (Event.status == "OPEN") & (Event.end_at <= datetime.now(UTC)),
            ),
        )
        .options(
            selectinload(EventRegistration.event).selectinload(Event.event_type),
        )
        .order_by(Event.end_at.desc(), Event.id)
    )
    return await paginate_statement(db, query, pagination)


async def feedback_for_events(
    db: AsyncSession, event_ids: list[uuid.UUID], user_id: uuid.UUID
):
    if not event_ids:
        return {}
    rows = await db.scalars(
        select(EventFeedback)
        .where(
            EventFeedback.event_id.in_(event_ids),
            EventFeedback.volunteer_user_id == user_id,
        )
        .options(selectinload(EventFeedback.volunteer).selectinload(User.profile))
    )
    return {row.event_id: row for row in rows}
