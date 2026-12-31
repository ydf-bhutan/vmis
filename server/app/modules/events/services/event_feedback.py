import uuid
from datetime import UTC, datetime
from typing import Literal

from fastapi import HTTPException
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.services.capture import capture
from app.modules.events.models import Event, EventFeedback, EventRegistration
from app.modules.events.repositories import feedback as feedback_repo
from app.modules.events.repositories.events import get_event
from app.modules.events.repositories.registrations import user_event_registration
from app.modules.events.schemas import (
    EVENT_FEEDBACK_PARAGRAPH_CHARACTER_LIMIT,
    EVENT_FEEDBACK_PARAGRAPH_WORD_LIMIT,
    EVENT_FEEDBACK_SHORT_ANSWER_CHARACTER_LIMIT,
    EVENT_FEEDBACK_SHORT_ANSWER_WORD_LIMIT,
    EventFeedbackInput,
    EventFeedbackQuestion,
    EventFeedbackQuestionsInput,
    EventFeedbackRead,
    EventFeedbackSummary,
    EventMyFeedbackRead,
    EventRead,
)
from app.modules.events.services.attendance import volunteer_attendance_review_required
from app.modules.events.services.event_access import (
    event_visibility_context,
    require_event_visible,
    require_owner_or_admin,
)
from app.modules.events.services.event_feedback_rules import feedback_questions_locked
from app.modules.events.services.event_views import event_read
from app.shared import PaginationParams


def event_feedback_read(feedback: EventFeedback) -> EventFeedbackRead:
    profile = feedback.volunteer.profile
    volunteer_name = (
        profile.full_name
        if profile and profile.full_name
        else " ".join(
            part
            for part in (
                profile.first_name if profile else None,
                profile.last_name if profile else None,
            )
            if part
        )
        or feedback.volunteer.email
    )
    return EventFeedbackRead(
        id=feedback.id,
        event_id=feedback.event_id,
        volunteer_user_id=feedback.volunteer_user_id,
        volunteer_name=volunteer_name,
        content=feedback.content,
        overall_rating=feedback.overall_rating,
        organization_rating=feedback.organization_rating,
        relevance_rating=feedback.relevance_rating,
        safety_rating=feedback.safety_rating,
        custom_answers=feedback.custom_answers or {},
        submitted_at=feedback.submitted_at,
    )


def _legacy_feedback_rating(
    questions: list[EventFeedbackQuestion], answers: dict[str, object], index: int
) -> int | None:
    question_id = f"00000000-0000-4000-8000-{index:012d}"
    question = next((item for item in questions if str(item.id) == question_id), None)
    value = answers.get(question_id)
    if (
        question is None
        or question.response_type != "RATING"
        or question.rating_max > 5
    ):
        return None
    return value if type(value) is int else None


async def list_my_event_feedback(
    db: AsyncSession, user_id: uuid.UUID, pagination: PaginationParams
):
    registrations, meta = await feedback_repo.list_my_feedback_events(
        db, user_id, pagination
    )
    feedback_by_event = await feedback_repo.feedback_for_events(
        db, [registration.event_id for registration in registrations], user_id
    )
    items = []
    for registration in registrations:
        feedback = feedback_by_event.get(registration.event_id)
        items.append(
            EventMyFeedbackRead(
                event_id=registration.event.id,
                event_title=registration.event.title,
                event_start_at=registration.event.start_at,
                event_end_at=registration.event.end_at,
                timezone_name=registration.event.timezone_name,
                feedback=event_feedback_read(feedback) if feedback else None,
            )
        )
    return items, meta


async def visible_feedback_event(
    db: AsyncSession, event_id: uuid.UUID, actor_id: uuid.UUID
) -> Event:
    event = await get_event(db, event_id)
    if event is None:
        raise HTTPException(404, "Event not found")
    is_admin, can_review = await event_visibility_context(db, actor_id)
    await require_event_visible(
        db, event, actor_id, is_admin=is_admin, can_review=can_review
    )
    return event


def feedback_questions(event: Event) -> list[EventFeedbackQuestion]:
    return [
        EventFeedbackQuestion.model_validate(item)
        for item in event.feedback_questions or []
    ]


def feedback_rating_id(event: Event) -> uuid.UUID | None:
    return next(
        (
            question.id
            for question in feedback_questions(event)
            if question.response_type == "RATING"
        ),
        None,
    )


async def list_event_feedback(
    db: AsyncSession,
    event_id: uuid.UUID,
    actor_id: uuid.UUID,
    pagination: PaginationParams,
    *,
    search: str | None = None,
    rating: int | None = None,
    has_comment: bool = False,
    sort_by: str = "newest",
):
    event = await visible_feedback_event(db, event_id, actor_id)
    feedback_rows, meta = await feedback_repo.list_event_feedback(
        db,
        event_id,
        pagination,
        search=search,
        rating=rating,
        has_comment=has_comment,
        sort_by=sort_by,
        rating_question_id=feedback_rating_id(event),
    )
    return [event_feedback_read(row) for row in feedback_rows], meta


async def event_feedback_summary(
    db: AsyncSession, event: Event
) -> EventFeedbackSummary:
    question_configs = {
        str(question.id): (
            question.response_type,
            question.options,
            question.rating_max,
        )
        for question in feedback_questions(event)
    }
    return EventFeedbackSummary.model_validate(
        await feedback_repo.summarize_event_feedback(db, event.id, question_configs)
    )


async def summarize_event_feedback(
    db: AsyncSession, event_id: uuid.UUID, actor_id: uuid.UUID
) -> EventFeedbackSummary:
    return await event_feedback_summary(
        db, await visible_feedback_event(db, event_id, actor_id)
    )


def get_feedback_question(
    event: Event, question_id: uuid.UUID
) -> EventFeedbackQuestion:
    for question in feedback_questions(event):
        if question.id == question_id:
            return question
    raise HTTPException(404, "Feedback question not found")


async def list_event_feedback_answers(
    db: AsyncSession,
    event_id: uuid.UUID,
    actor_id: uuid.UUID,
    pagination: PaginationParams,
    *,
    question_id: uuid.UUID,
    search: str | None,
    sort_by: Literal["newest", "oldest"],
):
    event = await visible_feedback_event(db, event_id, actor_id)
    question = get_feedback_question(event, question_id)
    if question.response_type not in {"SHORT_TEXT", "LONG_TEXT"}:
        raise HTTPException(422, "Choose a written feedback question")
    return await feedback_repo.list_event_feedback_answers(
        db,
        event.id,
        pagination,
        question_id=question.id,
        answer_search=search,
        sort_by=sort_by,
    )


async def delete_event_feedback(
    db: AsyncSession, event_id: uuid.UUID, actor_id: uuid.UUID
) -> int:
    event = await get_event(db, event_id, lock=True)
    if event is None:
        raise HTTPException(404, "Event not found")
    await require_owner_or_admin(db, event, actor_id)
    result = await db.execute(
        delete(EventFeedback)
        .where(EventFeedback.event_id == event_id)
        .returning(EventFeedback.id)
    )
    count = len(result.scalars().all())
    if count:
        await capture(
            db,
            actor_user_id=actor_id,
            action="EVENT_FEEDBACK_CLEARED",
            entity_type="event",
            entity_id=event.id,
            target={"name": event.title},
            changes={"deleted_count": count},
        )
    await db.commit()
    return count


async def delete_event_feedback_response(
    db: AsyncSession,
    event_id: uuid.UUID,
    feedback_id: uuid.UUID,
    actor_id: uuid.UUID,
) -> None:
    event = await get_event(db, event_id, lock=True)
    if event is None:
        raise HTTPException(404, "Event not found")
    await require_owner_or_admin(db, event, actor_id)
    deleted_id = await db.scalar(
        delete(EventFeedback)
        .where(EventFeedback.event_id == event_id, EventFeedback.id == feedback_id)
        .returning(EventFeedback.id)
    )
    if deleted_id is None:
        raise HTTPException(404, "Feedback response not found")
    await capture(
        db,
        actor_user_id=actor_id,
        action="EVENT_FEEDBACK_DELETED",
        entity_type="event",
        entity_id=event.id,
        target={"name": event.title},
        changes={"target_id": str(feedback_id)},
    )
    await db.commit()


async def update_feedback_questions(
    db: AsyncSession,
    event_id: uuid.UUID,
    data: EventFeedbackQuestionsInput,
    actor_id: uuid.UUID,
) -> EventRead:
    event = await get_event(db, event_id, lock=True)
    if event is None:
        raise HTTPException(404, "Event not found")
    await require_owner_or_admin(db, event, actor_id)
    if event.status in {"DRAFT", "REJECTED", "CANCELLED", "ARCHIVED"}:
        raise HTTPException(
            409, "Feedback questions cannot be changed in this event state"
        )
    if await feedback_questions_locked(db, event_id):
        raise HTTPException(
            409, "Feedback questions are locked because a volunteer has responded"
        )
    previous_questions = event.feedback_questions or []
    event.feedback_questions = [
        question.model_dump(mode="json") for question in data.questions
    ]
    if previous_questions != event.feedback_questions:
        await capture(
            db,
            actor_user_id=actor_id,
            action="EVENT_FEEDBACK_QUESTIONS_UPDATED",
            entity_type="event",
            entity_id=event.id,
            target={"name": event.title},
            changes={"question_count": len(data.questions)},
        )
    await db.commit()
    saved = await get_event(db, event_id)
    assert saved is not None
    return event_read(saved)


async def submit_event_feedback(
    db: AsyncSession,
    event_id: uuid.UUID,
    data: EventFeedbackInput,
    user_id: uuid.UUID,
) -> EventFeedbackRead:
    event = await get_event(db, event_id, lock=True)
    if event is None or event.published_at is None:
        raise HTTPException(404, "Event not found")
    if await user_event_registration(db, event_id, user_id) is None:
        raise HTTPException(403, "Only volunteers marked present can submit feedback")
    completed = event.status in {"COMPLETED", "ARCHIVED"} or (
        event.status == "OPEN"
        and event.end_at is not None
        and event.end_at <= datetime.now(UTC)
    )
    if not completed or event.cancelled_at is not None:
        raise HTTPException(409, "Feedback is available after the event is completed")
    registration = await db.scalar(
        select(EventRegistration)
        .where(
            EventRegistration.event_id == event_id,
            EventRegistration.volunteer_user_id == user_id,
            EventRegistration.status == "REGISTERED",
            EventRegistration.attendance_status == "PRESENT",
        )
        .with_for_update()
    )
    if registration is None or volunteer_attendance_review_required(
        event, registration, datetime.now(UTC)
    ):
        raise HTTPException(403, "Only volunteers marked present can submit feedback")
    feedback = await feedback_repo.get_event_feedback(db, event_id, user_id, lock=True)
    if feedback is not None:
        raise HTTPException(409, "Feedback has already been submitted and is read-only")
    question_rows = [
        EventFeedbackQuestion.model_validate(question)
        for question in (event.feedback_questions or [])
    ]
    allowed_answers = {str(question.id): question for question in question_rows}
    legacy_answers = {
        "00000000-0000-4000-8000-000000000001": data.overall_rating,
        "00000000-0000-4000-8000-000000000002": data.organization_rating,
        "00000000-0000-4000-8000-000000000003": data.relevance_rating,
        "00000000-0000-4000-8000-000000000004": data.safety_rating,
    }
    legacy_answers = {
        question_id: value
        for question_id, value in legacy_answers.items()
        if value is not None
    }
    answers = {**legacy_answers, **data.custom_answers}
    if set(answers) - set(allowed_answers):
        raise HTTPException(422, "Feedback contains an unknown custom question")
    normalized_answers: dict[str, object] = {}
    for question_id, question in allowed_answers.items():
        value = answers.get(question_id)
        if value is None or value == "" or value == []:
            if question.required:
                raise HTTPException(422, f"Answer “{question.prompt}” is required")
            continue
        if question.response_type == "RATING":
            valid = type(value) is int and 1 <= value <= question.rating_max
        elif question.response_type == "YES_NO":
            valid = type(value) is bool
        elif question.response_type == "SINGLE_CHOICE":
            valid = isinstance(value, str) and value in question.options
        elif question.response_type == "MULTIPLE_CHOICE":
            valid = (
                isinstance(value, list)
                and all(isinstance(item, str) for item in value)
                and len(value) == len(set(value))
                and all(item in question.options for item in value)
            )
        else:
            word_limit = (
                EVENT_FEEDBACK_SHORT_ANSWER_WORD_LIMIT
                if question.response_type == "SHORT_TEXT"
                else EVENT_FEEDBACK_PARAGRAPH_WORD_LIMIT
            )
            character_limit = (
                EVENT_FEEDBACK_SHORT_ANSWER_CHARACTER_LIMIT
                if question.response_type == "SHORT_TEXT"
                else EVENT_FEEDBACK_PARAGRAPH_CHARACTER_LIMIT
            )
            valid = (
                isinstance(value, str)
                and len(value.strip()) <= character_limit
                and len(value.split()) <= word_limit
            )
            if valid:
                value = value.strip()
        if not valid:
            raise HTTPException(422, f"Answer for “{question.prompt}” is invalid")
        normalized_answers[question_id] = value
    primary_rating = next(
        (question for question in question_rows if question.response_type == "RATING"),
        None,
    )
    primary_rating_value = (
        normalized_answers.get(str(primary_rating.id))
        if primary_rating is not None and primary_rating.rating_max <= 5
        else None
    )
    feedback = EventFeedback(
        event_id=event_id,
        volunteer_user_id=user_id,
        content=data.content,
        overall_rating=(
            primary_rating_value if type(primary_rating_value) is int else None
        ),
        organization_rating=_legacy_feedback_rating(
            question_rows, normalized_answers, 2
        ),
        relevance_rating=_legacy_feedback_rating(question_rows, normalized_answers, 3),
        safety_rating=_legacy_feedback_rating(question_rows, normalized_answers, 4),
        custom_answers=normalized_answers,
        submitted_at=datetime.now(UTC),
    )
    db.add(feedback)
    await capture(
        db,
        actor_user_id=user_id,
        action="EVENT_FEEDBACK_SUBMITTED",
        entity_type="event",
        entity_id=event.id,
        target={"name": event.title},
        changes={},
    )
    await db.commit()
    saved = await feedback_repo.get_event_feedback(db, event_id, user_id)
    assert saved is not None
    return event_feedback_read(saved)
