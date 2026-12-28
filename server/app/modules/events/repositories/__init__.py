import uuid
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    ColumnElement,
    and_,
    case,
    column,
    func,
    literal,
    or_,
    select,
    table,
)
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models import register_models

register_models()

from app.modules.coordinators.services.scope import (
    area_scope,
    organization_scope,
    role_exists,
)
from app.modules.event_types.models.event_type import EventType
from app.modules.events.models import (
    Event,
    EventApprovalRequest,
    EventAudienceUser,
    EventDzongkhag,
    EventFeedback,
    EventFile,
    EventFocusArea,
    EventGnhPillar,
    EventOrganization,
    EventRegistration,
    EventReport,
    EventReportFile,
    EventRequiredSkill,
    EventSaved,
    EventSdg,
    EventSession,
    EventSessionAttendance,
)
from app.modules.events.schemas import EventSummary
from app.modules.service_hours.models import CoordinatorServiceContribution
from app.modules.users.models import GenderCode, User, UserProfile
from app.shared import PaginationParams, paginate_statement
from app.shared.responses import paginate_mappings


def co_managed_event(actor_id: uuid.UUID, *, read_only: bool = False):
    return (
        select(CoordinatorServiceContribution.id)
        .where(
            CoordinatorServiceContribution.event_id == Event.id,
            CoordinatorServiceContribution.user_id == actor_id,
            CoordinatorServiceContribution.manages_event.is_(True),
            or_(
                organization_scope(actor_id, read_only=read_only).exists(),
                area_scope(actor_id, read_only=read_only).exists(),
            ),
        )
        .correlate(Event)
        .exists()
    )


def managed_event(actor_id: uuid.UUID, *, read_only: bool = False):
    return or_(
        Event.created_by_user_id == actor_id,
        co_managed_event(actor_id, read_only=read_only),
    )


def draft_visible(actor_id: uuid.UUID):
    """Drafts are private to their creator and co-managers.

    Seeing every event (``events.manage_all``) does not extend to unfinished
    work: an event becomes visible to others once it is submitted or published.
    """
    return or_(Event.status != "DRAFT", managed_event(actor_id, read_only=True))


async def visible_event_ids(
    db: AsyncSession,
    actor_id: uuid.UUID,
    event_ids: set[uuid.UUID],
    *,
    is_admin: bool,
    can_review: bool,
) -> set[uuid.UUID]:
    """The listed events ``require_event_visible(read_only=True)`` would allow."""
    if not event_ids:
        return set()
    conditions = [managed_event(actor_id, read_only=True)]
    if is_admin:
        conditions.append(Event.status != "DRAFT")
    if can_review:
        conditions.append(Event.status == "PENDING_APPROVAL")
        conditions.append(
            select(EventApprovalRequest.id)
            .where(
                EventApprovalRequest.event_id == Event.id,
                EventApprovalRequest.request_type == "CHANGE",
                EventApprovalRequest.status == "PENDING",
            )
            .exists()
        )
    return set(
        await db.scalars(
            select(Event.id).where(Event.id.in_(event_ids), or_(*conditions))
        )
    )


async def on_event_team(db: AsyncSession, event: Event, user_id: uuid.UUID) -> bool:
    """The creator and assigned coordinators run the event; they are not participants.

    Their service is credited through coordinator contributions, and they mark
    the attendance and certificates that participants receive.
    """
    if event.created_by_user_id == user_id:
        return True
    return bool(
        await db.scalar(
            select(
                select(CoordinatorServiceContribution.id)
                .where(
                    CoordinatorServiceContribution.event_id == event.id,
                    CoordinatorServiceContribution.user_id == user_id,
                )
                .exists()
            )
        )
    )


async def co_managed_event_ids(
    db: AsyncSession,
    actor_id: uuid.UUID,
    event_ids: list[uuid.UUID],
    *,
    read_only: bool = False,
) -> set[uuid.UUID]:
    if not event_ids:
        return set()
    return set(
        await db.scalars(
            select(Event.id).where(
                Event.id.in_(event_ids), co_managed_event(actor_id, read_only=read_only)
            )
        )
    )


EVENT_LOAD = (
    selectinload(Event.event_type),
    selectinload(Event.skill_links).selectinload(EventRequiredSkill.skill),
    selectinload(Event.focus_area_links).selectinload(EventFocusArea.focus_area),
    selectinload(Event.sdg_links).selectinload(EventSdg.sdg),
    selectinload(Event.gnh_pillar_links).selectinload(EventGnhPillar.gnh_pillar),
    selectinload(Event.audience_user_links).selectinload(EventAudienceUser.user),
    selectinload(Event.organization_links).selectinload(EventOrganization.organization),
    selectinload(Event.dzongkhag_links).selectinload(EventDzongkhag.dzongkhag),
    selectinload(Event.banner_image_file),
    selectinload(Event.file_links).selectinload(EventFile.file),
    selectinload(Event.approval_requests),
    selectinload(Event.sessions),
)


async def get_event(db: AsyncSession, event_id: uuid.UUID, *, lock: bool = False):
    query = select(Event).where(Event.id == event_id).options(*EVENT_LOAD)
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    return await db.scalar(query)


async def report_statuses(
    db: AsyncSession, event_ids: list[uuid.UUID]
) -> dict[uuid.UUID, str]:
    """Each listed event's report workflow status; events without a report are absent."""
    if not event_ids:
        return {}
    rows = await db.execute(
        select(EventReport.event_id, EventReport.status).where(
            EventReport.event_id.in_(event_ids)
        )
    )
    return {event_id: status for event_id, status in rows}


async def get_event_report(
    db: AsyncSession, event_id: uuid.UUID, *, lock: bool = False
):
    statement = (
        select(EventReport)
        .where(EventReport.event_id == event_id)
        .options(
            selectinload(EventReport.attachments).selectinload(EventReportFile.file)
        )
    )
    if lock:
        statement = statement.with_for_update().execution_options(
            populate_existing=True
        )
    return await db.scalar(statement)


def report_reviewer(actor_id: uuid.UUID):
    """Use the reporting view so organization events inherit their district."""
    districts = table(
        "event_reporting_dzongkhags", column("event_id"), column("dzongkhag_id")
    )
    return or_(
        and_(
            EventReport.workflow_stage == "ADMIN_REVIEW", role_exists(actor_id, "ADMIN")
        ),
        and_(
            EventReport.workflow_stage == "DZONGKHAG_REVIEW",
            select(districts.c.event_id)
            .where(
                districts.c.event_id == EventReport.event_id,
                districts.c.dzongkhag_id.in_(area_scope(actor_id)),
            )
            .correlate(EventReport)
            .exists(),
        ),
    )


async def can_review_report(
    db: AsyncSession, actor_id: uuid.UUID, event_id: uuid.UUID
) -> bool:
    from app.modules.permissions.repositories import get_user_permission_codes

    if "reports.read" not in await get_user_permission_codes(db, actor_id):
        return False
    return bool(
        await db.scalar(
            select(EventReport.id).where(
                EventReport.event_id == event_id,
                EventReport.status.in_(("SUBMITTED", "RETURNED")),
                EventReport.submitted_by_user_id != actor_id,
                report_reviewer(actor_id),
            )
        )
    )


def _report_tracker(
    actor_id: uuid.UUID, permissions: set[str], search: str | None, scope: str
):
    # Start from events so an absent report still contributes to the counts.
    query = (
        select(
            Event.id.label("event_id"),
            func.coalesce(EventReport.status, "NOT_SUBMITTED").label("report_status"),
        )
        .select_from(Event)
        .outerjoin(EventReport, EventReport.event_id == Event.id)
        .join(EventType, EventType.id == Event.event_type_id)
        .where(
            Event.published_at.is_not(None),
            Event.cancelled_at.is_(None),
            Event.status == "COMPLETED",
        )
    )
    admin = "events.manage_all" in permissions
    if not admin or scope == "mine":
        visible = managed_event(actor_id, read_only=True)
        if scope == "all" and "reports.read" in permissions:
            districts = table(
                "event_reporting_dzongkhags", column("event_id"), column("dzongkhag_id")
            )
            cluster = and_(
                Event.id.in_(select(EventOrganization.event_id)),
                Event.id.in_(
                    select(districts.c.event_id).where(
                        districts.c.dzongkhag_id.in_(area_scope(actor_id))
                    )
                ),
            )
            visible = or_(
                visible,
                cluster,
                and_(
                    EventReport.status.in_(("SUBMITTED", "RETURNED")),
                    report_reviewer(actor_id),
                ),
            )
        query = query.where(visible)
    if search and search.strip():
        term = f"%{search.strip()}%"
        fields: list[ColumnElement[bool]] = [
            Event.title.ilike(term),
            EventType.name.ilike(term),
            Event.venue_name.ilike(term),
        ]
        if admin:
            fields.append(
                and_(
                    EventReport.status != "DRAFT",
                    EventReport.submitted_by_user_id.in_(
                        select(User.id)
                        .outerjoin(UserProfile, UserProfile.user_id == User.id)
                        .where(
                            or_(
                                User.email.ilike(term),
                                UserProfile.full_name.ilike(term),
                            )
                        )
                    ),
                )
            )
        query = query.where(or_(*fields))
    return query


async def event_report_summary(
    db: AsyncSession,
    actor_id: uuid.UUID,
    permissions: set[str],
    search: str | None,
    scope: str,
):
    rows = _report_tracker(actor_id, permissions, search, scope).subquery()
    status = rows.c.report_status
    query = select(
        func.count().label("total"),
        func.count().filter(status == "NOT_SUBMITTED").label("not_submitted"),
        func.count().filter(status == "DRAFT").label("draft"),
        func.count().filter(status.in_(("SUBMITTED", "APPROVED"))).label("submitted"),
        func.count().filter(status == "RETURNED").label("returned"),
    ).select_from(rows)
    return (await db.execute(query)).mappings().one()


async def list_event_reports(
    db: AsyncSession,
    pagination: PaginationParams,
    *,
    actor_id: uuid.UUID,
    permissions: set[str],
    search: str | None,
    report_status: str | None,
    event_status: str | None,
    scope: str,
):
    query = _report_tracker(actor_id, permissions, search, scope)
    managed = managed_event(actor_id, read_only=True)
    editable = and_(
        literal("events.update" in permissions),
        or_(
            co_managed_event(actor_id),
            and_(
                Event.created_by_user_id == actor_id,
                or_(
                    role_exists(actor_id, "ADMIN"),
                    Event.id.in_(
                        select(EventOrganization.event_id).where(
                            EventOrganization.organization_id.in_(
                                organization_scope(actor_id)
                            )
                        )
                    ),
                    Event.id.in_(
                        select(EventDzongkhag.event_id).where(
                            EventDzongkhag.dzongkhag_id.in_(area_scope(actor_id))
                        )
                    ),
                ),
            ),
        ),
    )
    reviewer = and_(
        literal("reports.read" in permissions),
        EventReport.status.in_(("SUBMITTED", "RETURNED")),
        EventReport.submitted_by_user_id != actor_id,
        report_reviewer(actor_id),
    )
    query = query.add_columns(
        Event.title.label("event_title"),
        EventType.name.label("event_type_name"),
        Event.start_at.label("event_start_at"),
        Event.end_at.label("event_end_at"),
        Event.timezone_name,
        Event.status.label("event_status"),
        Event.venue_name.label("location"),
        EventReport.id.label("report_id"),
        EventReport.submitted_at,
        EventReport.submitted_by_user_id,
        EventReport.review_comment,
        editable.label("can_edit"),
        managed.label("managed"),
        reviewer.label("reviewer"),
    )
    if event_status and event_status != "COMPLETED":
        query = query.where(Event.status == event_status)
    if report_status == "NOT_SUBMITTED":
        query = query.where(EventReport.id.is_(None))
    elif report_status == "SUBMITTED":
        query = query.where(EventReport.status.in_(("SUBMITTED", "APPROVED")))
    elif report_status:
        query = query.where(EventReport.status == report_status)
    priority = case(
        (EventReport.status == "RETURNED", 0),
        (EventReport.id.is_(None), 1),
        (EventReport.status == "DRAFT", 2),
        else_=3,
    )
    return await paginate_mappings(
        db, query.order_by(priority, Event.start_at.desc(), Event.id), pagination
    )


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


async def list_my_participation(
    db: AsyncSession,
    user_id: uuid.UUID,
    pagination: PaginationParams,
    *,
    period: str,
    search: str | None,
):
    now = datetime.now(UTC)
    query = (
        select(EventRegistration)
        .join(Event, Event.id == EventRegistration.event_id)
        .join(EventType, EventType.id == Event.event_type_id)
        .where(
            EventRegistration.volunteer_user_id == user_id,
            EventRegistration.status.in_(["REGISTERED", "WAITLISTED"]),
            Event.cancelled_at.is_(None),
            Event.published_at.is_not(None),
        )
        .options(
            selectinload(EventRegistration.event).selectinload(Event.event_type),
            selectinload(EventRegistration.event).selectinload(Event.banner_image_file),
            selectinload(EventRegistration.event).selectinload(Event.sessions),
        )
    )
    event_finished = or_(
        Event.status.in_(("COMPLETED", "ARCHIVED")),
        Event.end_at <= now,
    )
    if period == "UPCOMING":
        query = query.where(Event.start_at > now, ~event_finished)
    elif period == "COMPLETED":
        query = query.where(event_finished, EventRegistration.status == "REGISTERED")
    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.where(
            or_(
                Event.title.ilike(term),
                Event.description.ilike(term),
                Event.venue_name.ilike(term),
                Event.address.ilike(term),
                EventType.name.ilike(term),
            )
        )
    return await paginate_statement(
        db,
        query.order_by(Event.start_at.desc(), Event.id),
        pagination,
    )


async def my_participation_summary(
    db: AsyncSession, user_id: uuid.UUID, now: datetime
) -> tuple[int, int]:
    registration_scope = (
        EventRegistration.volunteer_user_id == user_id,
        Event.cancelled_at.is_(None),
        Event.published_at.is_not(None),
    )
    upcoming = await db.scalar(
        select(func.count(EventRegistration.id))
        .select_from(EventRegistration)
        .join(Event, Event.id == EventRegistration.event_id)
        .where(
            *registration_scope,
            EventRegistration.status.in_(["REGISTERED", "WAITLISTED"]),
            Event.end_at > now,
            Event.status.not_in(("COMPLETED", "ARCHIVED")),
        )
    )
    past_session_days = await db.scalar(
        select(func.count(EventSession.id))
        .select_from(EventRegistration)
        .join(Event, Event.id == EventRegistration.event_id)
        .join(EventSession, EventSession.event_id == Event.id)
        .outerjoin(
            EventSessionAttendance,
            and_(
                EventSessionAttendance.event_session_id == EventSession.id,
                EventSessionAttendance.registration_id == EventRegistration.id,
            ),
        )
        .where(
            *registration_scope,
            EventRegistration.status == "REGISTERED",
            EventSession.end_at <= now,
            or_(
                EventSessionAttendance.id.is_(None),
                EventSessionAttendance.attendance_status == "NOT_MARKED",
                EventSessionAttendance.attendance_review_required.is_(True),
            ),
        )
    )
    legacy_days = await db.scalar(
        select(func.count(EventRegistration.id))
        .select_from(EventRegistration)
        .join(Event, Event.id == EventRegistration.event_id)
        .where(
            *registration_scope,
            EventRegistration.status == "REGISTERED",
            Event.end_at <= now,
            ~Event.sessions.any(),
            or_(
                EventRegistration.attendance_status == "NOT_MARKED",
                EventRegistration.attendance_review_required.is_(True),
                and_(
                    EventRegistration.check_in_at.is_not(None),
                    EventRegistration.check_out_at.is_(None),
                    EventRegistration.attendance_review_resolved.is_(False),
                ),
            ),
        )
    )
    return int(upcoming or 0), int(past_session_days or 0) + int(legacy_days or 0)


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


async def list_events(
    db: AsyncSession,
    pagination: PaginationParams,
    *,
    search: str | None,
    status: str | None,
    approval_status: str | None,
    sort_by: str,
    sort_order: str,
    actor_id: uuid.UUID,
    is_admin: bool,
    can_review: bool,
    mine: bool = False,
    event_type_ids: list[uuid.UUID] | None = None,
    focus_area_ids: list[uuid.UUID] | None = None,
    sdg_ids: list[uuid.UUID] | None = None,
    gnh_pillar_ids: list[uuid.UUID] | None = None,
    participation_format: str | None = None,
    start_at_from: datetime | None = None,
    start_at_to: datetime | None = None,
):
    now = datetime.now(UTC)
    query = (
        select(Event).join(EventType).join(User, Event.created_by_user_id == User.id)
    )
    conditions = []
    if mine:
        conditions.append(managed_event(actor_id, read_only=True))
    if is_admin:
        conditions.append(draft_visible(actor_id))
    else:
        own_events = managed_event(actor_id, read_only=True)
        conditions.append(
            or_(
                own_events,
                Event.status == "PENDING_APPROVAL",
                Event.approval_requests.any(
                    (EventApprovalRequest.request_type == "CHANGE")
                    & (EventApprovalRequest.status == "PENDING")
                ),
            )
            if can_review
            else own_events
        )
    if status == "COMPLETED":
        conditions.append(
            or_(
                Event.status == "COMPLETED",
                (Event.status == "OPEN") & (Event.end_at <= now),
            )
        )
    elif status in {"OPEN", "FULL"}:
        registered_count = (
            select(func.count(EventRegistration.id))
            .where(
                EventRegistration.event_id == Event.id,
                EventRegistration.status == "REGISTERED",
            )
            .scalar_subquery()
        )
        is_full = Event.capacity.is_not(None) & (Event.capacity <= registered_count)
        conditions.extend(
            [
                Event.status == "OPEN",
                (Event.end_at.is_(None)) | (Event.end_at > now),
                is_full if status == "FULL" else ~is_full,
            ]
        )
    elif status:
        conditions.append(Event.status == status)
    if approval_status:
        conditions.append(Event.approval_status == approval_status)
    if event_type_ids:
        conditions.append(Event.event_type_id.in_(event_type_ids))
    if focus_area_ids:
        conditions.append(
            Event.focus_area_links.any(EventFocusArea.focus_area_id.in_(focus_area_ids))
        )
    if sdg_ids:
        conditions.append(Event.sdg_links.any(EventSdg.sdg_id.in_(sdg_ids)))
    if gnh_pillar_ids:
        conditions.append(
            Event.gnh_pillar_links.any(EventGnhPillar.gnh_pillar_id.in_(gnh_pillar_ids))
        )
    if participation_format:
        conditions.append(Event.participation_format == participation_format)
    if start_at_from is not None:
        conditions.append(Event.start_at >= start_at_from)
    if start_at_to is not None:
        conditions.append(Event.start_at <= start_at_to)
    if search and search.strip():
        term = f"%{search.strip()}%"
        conditions.append(
            or_(
                Event.title.ilike(term),
                Event.venue_name.ilike(term),
                Event.address.ilike(term),
                EventType.name.ilike(term),
                User.email.ilike(term),
                User.profile.has(
                    or_(
                        UserProfile.full_name.ilike(term),
                        UserProfile.first_name.ilike(term),
                        UserProfile.last_name.ilike(term),
                    )
                ),
            )
        )
    if conditions:
        query = query.where(*conditions)
    column = Event.start_at if sort_by == "start_at" else Event.created_at
    query = query.order_by(
        column.desc() if sort_order == "desc" else column.asc(), Event.id
    )
    query = query.options(*EVENT_LOAD).distinct()
    return await paginate_statement(db, query, pagination)


async def list_calendar_events(
    db: AsyncSession,
    range_start: datetime,
    range_end: datetime,
    *,
    actor_id: uuid.UUID,
    is_admin: bool,
    can_review: bool,
):
    query = (
        select(Event)
        .where(
            Event.start_at.is_not(None),
            Event.start_at < range_end,
            or_(Event.end_at.is_(None), Event.end_at > range_start),
        )
        .options(*EVENT_LOAD)
        .order_by(Event.start_at, Event.id)
    )
    if is_admin:
        query = query.where(draft_visible(actor_id))
    else:
        query = query.where(
            or_(
                managed_event(actor_id, read_only=True),
                Event.status == "PENDING_APPROVAL",
            )
            if can_review
            else managed_event(actor_id, read_only=True)
        )
    return list(await db.scalars(query))


async def summary(
    db: AsyncSession,
    *,
    actor_id: uuid.UUID,
    is_admin: bool,
    can_review: bool = False,
    mine: bool = False,
) -> EventSummary:
    now = datetime.now(UTC)
    total = func.count(Event.id)
    registered_count = (
        select(func.count(EventRegistration.id))
        .where(
            EventRegistration.event_id == Event.id,
            EventRegistration.status == "REGISTERED",
        )
        .scalar_subquery()
    )
    opened = func.count(Event.id).filter(
        (Event.status == "OPEN")
        & ((Event.end_at.is_(None)) | (Event.end_at > now))
        & or_(Event.capacity.is_(None), Event.capacity > registered_count)
    )
    full = func.count(Event.id).filter(
        (Event.status == "OPEN")
        & ((Event.end_at.is_(None)) | (Event.end_at > now))
        & Event.capacity.is_not(None)
        & (Event.capacity <= registered_count)
    )
    awaiting = func.count(Event.id).filter(Event.status == "PENDING_APPROVAL")
    completed = func.count(Event.id).filter(
        (Event.status == "COMPLETED")
        | ((Event.status == "OPEN") & (Event.end_at <= now))
    )
    cancelled = func.count(Event.id).filter(Event.status == "CANCELLED")
    statement = select(total, opened, full, awaiting, completed, cancelled)
    scope = (
        managed_event(actor_id, read_only=True)
        if mine or not is_admin
        else draft_visible(actor_id)
    )
    statement = statement.where(scope)
    values = (await db.execute(statement)).one()
    awaiting_approval = values[3]
    if can_review and not is_admin and not mine:
        # Reviewers see every event awaiting review in the list, so count them all.
        awaiting_approval = (
            await db.scalar(
                select(func.count(Event.id)).where(Event.status == "PENDING_APPROVAL")
            )
            or 0
        )
    attendance_query = (
        select(func.count(EventRegistration.id))
        .select_from(EventRegistration)
        .join(Event, Event.id == EventRegistration.event_id)
        .where(
            EventRegistration.status == "REGISTERED",
            EventRegistration.attendance_review_required.is_(True),
            Event.cancelled_at.is_(None),
        )
    )
    attendance_query = attendance_query.where(scope)
    attendance_to_review = await db.scalar(attendance_query)
    return EventSummary(
        total=values[0],
        open=values[1],
        full=values[2],
        awaiting_approval=awaiting_approval,
        completed=values[4],
        cancelled=values[5],
        attendance_to_review=attendance_to_review or 0,
    )


async def participant_counts(
    db: AsyncSession, event_ids: list[uuid.UUID]
) -> dict[uuid.UUID, tuple[int, int]]:
    if not event_ids:
        return {}
    rows = await db.execute(
        select(
            EventRegistration.event_id,
            func.count(EventRegistration.id).filter(
                EventRegistration.status == "REGISTERED"
            ),
            func.count(EventRegistration.id).filter(
                (EventRegistration.status == "REGISTERED")
                & (EventRegistration.attendance_status == "PRESENT")
                & (EventRegistration.attendance_review_required.is_(False))
            ),
        )
        .where(EventRegistration.event_id.in_(event_ids))
        .group_by(EventRegistration.event_id)
    )
    return {row[0]: (row[1], row[2]) for row in rows}


async def participant_summary_counts(
    db: AsyncSession, event_id: uuid.UUID
) -> tuple[int, int, int, int, int, dict[str, int]]:
    registered = EventRegistration.status == "REGISTERED"
    active_profile = User.deleted_at.is_(None)
    row = (
        await db.execute(
            select(
                func.count(EventRegistration.id).filter(registered),
                func.count(EventRegistration.id).filter(
                    EventRegistration.status == "CANCELLED"
                ),
                func.count(EventRegistration.id).filter(
                    registered
                    & (EventRegistration.attendance_status == "PRESENT")
                    & EventRegistration.attendance_review_required.is_(False)
                ),
                func.count(EventRegistration.id).filter(
                    registered
                    & (EventRegistration.attendance_status == "ABSENT")
                    & EventRegistration.attendance_review_required.is_(False)
                ),
                func.count(EventRegistration.id).filter(
                    registered & EventRegistration.attendance_review_required.is_(True)
                ),
                func.count(EventRegistration.id).filter(
                    registered
                    & active_profile
                    & (UserProfile.gender == GenderCode.FEMALE)
                ),
                func.count(EventRegistration.id).filter(
                    registered
                    & active_profile
                    & (UserProfile.gender == GenderCode.MALE)
                ),
                func.count(EventRegistration.id).filter(
                    registered
                    & active_profile
                    & (UserProfile.gender == GenderCode.OTHER)
                ),
                func.count(EventRegistration.id).filter(
                    registered
                    & active_profile
                    & (
                        UserProfile.gender.is_(None)
                        | (UserProfile.gender == GenderCode.PREFER_NOT_TO_SAY)
                    )
                ),
            )
            .select_from(EventRegistration)
            .outerjoin(User, User.id == EventRegistration.volunteer_user_id)
            .outerjoin(UserProfile, UserProfile.user_id == User.id)
            .where(EventRegistration.event_id == event_id)
        )
    ).one()
    return (
        row[0],
        row[1],
        row[2],
        row[3],
        row[4],
        {
            "FEMALE": row[5],
            "MALE": row[6],
            "OTHER": row[7],
            "UNSPECIFIED": row[8],
        },
    )


async def event_report_participant_counts(
    db: AsyncSession, event_id: uuid.UUID
) -> tuple[int, dict[str, int]]:
    confirmed = (
        (EventRegistration.status == "REGISTERED")
        & (EventRegistration.attendance_status == "PRESENT")
        & EventRegistration.attendance_review_required.is_(False)
        & User.deleted_at.is_(None)
    )
    row = (
        await db.execute(
            select(
                func.count(EventRegistration.id).filter(confirmed),
                func.count(EventRegistration.id).filter(
                    confirmed & (UserProfile.gender == GenderCode.FEMALE)
                ),
                func.count(EventRegistration.id).filter(
                    confirmed & (UserProfile.gender == GenderCode.MALE)
                ),
                func.count(EventRegistration.id).filter(
                    confirmed & (UserProfile.gender == GenderCode.OTHER)
                ),
                func.count(EventRegistration.id).filter(
                    confirmed
                    & (
                        UserProfile.gender.is_(None)
                        | (UserProfile.gender == GenderCode.PREFER_NOT_TO_SAY)
                    )
                ),
            )
            .select_from(EventRegistration)
            .outerjoin(User, User.id == EventRegistration.volunteer_user_id)
            .outerjoin(UserProfile, UserProfile.user_id == User.id)
            .where(EventRegistration.event_id == event_id)
        )
    ).one()
    return row[0], {
        "FEMALE": row[1],
        "MALE": row[2],
        "OTHER": row[3],
        "UNSPECIFIED": row[4],
    }


def public_event_visibility(now: datetime):
    return (
        (Event.visibility_scope == "ALL_VOLUNTEERS")
        & (Event.status == "OPEN")
        & (Event.published_at <= now)
        & Event.cancelled_at.is_(None)
        & Event.archived_at.is_(None)
        & Event.completed_at.is_(None)
        & (Event.end_at > now)
    )


def _public_events(now: datetime):
    return (
        select(
            Event.id,
            Event.title,
            EventType.name.label("event_type_name"),
            Event.start_at,
            Event.end_at,
            Event.timezone_name,
            Event.participation_format,
            Event.registration_closes_at,
            Event.banner_file_id,
            Event.banner_theme,
        )
        .join(EventType)
        .where(public_event_visibility(now))
    )


async def public_event_detail(db: AsyncSession, event_id: uuid.UUID, *, now: datetime):
    query = (
        _public_events(now)
        .add_columns(Event.description, Event.venue_name, Event.min_age, Event.max_age)
        .where(
            Event.id == event_id,
            Event.start_at.is_not(None),
            Event.registration_closes_at.is_not(None),
        )
    )
    return (await db.execute(query)).mappings().one_or_none()


async def public_upcoming_events(
    db: AsyncSession, pagination: PaginationParams, *, now: datetime
):
    query = (
        _public_events(now)
        .where(Event.start_at > now, Event.registration_closes_at >= now)
        .order_by(Event.start_at, Event.id)
    )
    return await paginate_mappings(db, query, pagination)


async def volunteer_opportunities(
    db: AsyncSession,
    pagination: PaginationParams,
    *,
    user_id: uuid.UUID,
    organization_ids: set[uuid.UUID],
    location_ids: set[uuid.UUID],
    search: str | None,
    audience: str = "ALL",
    saved_only: bool = False,
    participation_format: str | None = None,
):
    now = datetime.now(UTC)
    query = (
        select(Event)
        .join(EventType)
        .options(selectinload(Event.event_type), selectinload(Event.banner_image_file))
    )
    if saved_only:
        query = query.where(
            Event.status.in_(("OPEN", "COMPLETED", "ARCHIVED")),
            Event.published_at.is_not(None),
            Event.cancelled_at.is_(None),
            Event.id.in_(
                select(EventSaved.event_id).where(
                    EventSaved.volunteer_user_id == user_id
                )
            ),
        )
    else:
        query = query.where(
            Event.status == "OPEN",
            Event.published_at.is_not(None),
            Event.cancelled_at.is_(None),
            Event.end_at > now,
            or_(
                Event.registration_closes_at >= now,
                Event.registrations.any(
                    (EventRegistration.volunteer_user_id == user_id)
                    & (EventRegistration.status == "REGISTERED")
                ),
            ),
        )
    if participation_format:
        query = query.where(Event.participation_format == participation_format)
    query = query.order_by(Event.start_at, Event.id)
    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.where(
            or_(
                Event.title.ilike(term),
                Event.description.ilike(term),
                EventType.name.ilike(term),
            )
        )
    organization_match = Event.organization_links.any(
        EventOrganization.organization_id.in_(organization_ids)
    )
    designated = or_(
        organization_match,
        Event.dzongkhag_links.any(EventDzongkhag.dzongkhag_id.in_(location_ids)),
        Event.audience_user_links.any(EventAudienceUser.user_id == user_id),
    )
    if audience == "ORGANIZATION":
        query = query.where(organization_match)
    elif audience == "DESIGNATED":
        query = query.where(Event.visibility_scope == "RESTRICTED", designated)
    else:
        query = query.where(or_(Event.visibility_scope == "ALL_VOLUNTEERS", designated))
    return await paginate_statement(db, query, pagination)


async def saved_event_ids(
    db: AsyncSession, event_ids: list[uuid.UUID], user_id: uuid.UUID
) -> set[uuid.UUID]:
    if not event_ids:
        return set()
    return set(
        (
            await db.scalars(
                select(EventSaved.event_id).where(
                    EventSaved.event_id.in_(event_ids),
                    EventSaved.volunteer_user_id == user_id,
                )
            )
        ).all()
    )


async def get_saved_event(
    db: AsyncSession, event_id: uuid.UUID, user_id: uuid.UUID, *, lock: bool = False
):
    query = select(EventSaved).where(
        EventSaved.event_id == event_id,
        EventSaved.volunteer_user_id == user_id,
    )
    if lock:
        query = query.with_for_update()
    return await db.scalar(query)


async def user_event_registration(
    db: AsyncSession, event_id: uuid.UUID, user_id: uuid.UUID
):
    return await db.scalar(
        select(EventRegistration).where(
            EventRegistration.event_id == event_id,
            EventRegistration.volunteer_user_id == user_id,
        )
    )


async def user_registration_statuses_by_event(
    db: AsyncSession, event_ids: list[uuid.UUID], user_id: uuid.UUID
) -> dict[uuid.UUID, str]:
    if not event_ids:
        return {}
    return dict(
        (
            await db.execute(
                select(EventRegistration.event_id, EventRegistration.status).where(
                    EventRegistration.event_id.in_(event_ids),
                    EventRegistration.volunteer_user_id == user_id,
                )
            )
        ).all()
    )


async def event_participants(
    db: AsyncSession,
    event_id: uuid.UUID,
    pagination: PaginationParams,
    *,
    search: str | None,
    attendance_status: str | None,
    registration_status: str | None,
    session_id: uuid.UUID | None = None,
):
    query = (
        select(EventRegistration)
        .join(User, User.id == EventRegistration.volunteer_user_id)
        .outerjoin(UserProfile, UserProfile.user_id == User.id)
        .where(
            EventRegistration.event_id == event_id,
            User.deleted_at.is_(None),
        )
    )
    if registration_status != "WAITLISTED":
        query = query.where(EventRegistration.status != "WAITLISTED")
    if registration_status:
        query = query.where(EventRegistration.status == registration_status)
    if session_id is not None:
        query = query.outerjoin(
            EventSessionAttendance,
            and_(
                EventSessionAttendance.registration_id == EventRegistration.id,
                EventSessionAttendance.event_session_id == session_id,
            ),
        )
    if attendance_status:
        query = query.where(EventRegistration.status == "REGISTERED")
        if session_id is not None and attendance_status == "REVIEW_REQUIRED":
            query = query.where(
                EventSessionAttendance.attendance_review_required.is_(True)
            )
        elif session_id is not None and attendance_status == "NOT_MARKED":
            query = query.where(
                or_(
                    EventSessionAttendance.id.is_(None),
                    and_(
                        EventSessionAttendance.attendance_status == "NOT_MARKED",
                        EventSessionAttendance.attendance_review_required.is_(False),
                    ),
                )
            )
        elif session_id is not None:
            query = query.where(
                EventSessionAttendance.attendance_status == attendance_status,
                EventSessionAttendance.attendance_review_required.is_(False),
            )
        elif attendance_status == "REVIEW_REQUIRED":
            query = query.where(EventRegistration.attendance_review_required.is_(True))
        else:
            query = query.where(
                EventRegistration.attendance_status == attendance_status,
                EventRegistration.attendance_review_required.is_(False),
            )
    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.where(
            or_(
                User.email.ilike(term),
                UserProfile.full_name.ilike(term),
                UserProfile.first_name.ilike(term),
                UserProfile.last_name.ilike(term),
            )
        )
    query = query.options(
        selectinload(EventRegistration.volunteer).selectinload(User.profile),
        selectinload(EventRegistration.session_attendance).selectinload(
            EventSessionAttendance.session
        ),
    )
    if registration_status == "WAITLISTED":
        query = query.where(EventRegistration.waitlisted_at.is_not(None)).order_by(
            EventRegistration.waitlisted_at, EventRegistration.id
        )
    else:
        query = query.order_by(
            EventRegistration.status.desc(),
            UserProfile.last_name,
            UserProfile.first_name,
            User.email,
        )
    return await paginate_statement(db, query, pagination)


async def event_session_attendance_summary(
    db: AsyncSession, event_id: uuid.UUID, session_id: uuid.UUID
) -> dict[str, int | uuid.UUID]:
    row = (
        await db.execute(
            select(
                func.count(EventRegistration.id),
                func.count(EventRegistration.id).filter(
                    EventSessionAttendance.attendance_status == "PRESENT",
                    EventSessionAttendance.attendance_review_required.is_(False),
                ),
                func.count(EventRegistration.id).filter(
                    EventSessionAttendance.attendance_status == "ABSENT",
                    EventSessionAttendance.attendance_review_required.is_(False),
                ),
                func.count(EventRegistration.id).filter(
                    or_(
                        EventSessionAttendance.id.is_(None),
                        and_(
                            EventSessionAttendance.attendance_status == "NOT_MARKED",
                            EventSessionAttendance.attendance_review_required.is_(
                                False
                            ),
                        ),
                    )
                ),
                func.count(EventRegistration.id).filter(
                    EventSessionAttendance.attendance_review_required.is_(True)
                ),
            )
            .select_from(EventRegistration)
            .join(User, User.id == EventRegistration.volunteer_user_id)
            .outerjoin(
                EventSessionAttendance,
                and_(
                    EventSessionAttendance.registration_id == EventRegistration.id,
                    EventSessionAttendance.event_session_id == session_id,
                ),
            )
            .where(
                EventRegistration.event_id == event_id,
                EventRegistration.status == "REGISTERED",
                User.deleted_at.is_(None),
            )
        )
    ).one()
    return {
        "session_id": session_id,
        "registered_count": row[0],
        "present_count": row[1],
        "absent_count": row[2],
        "not_marked_count": row[3],
        "review_count": row[4],
    }


async def event_participant(
    db: AsyncSession, event_id: uuid.UUID, registration_id: uuid.UUID
):
    return await db.scalar(
        select(EventRegistration)
        .join(User, User.id == EventRegistration.volunteer_user_id)
        .where(
            EventRegistration.event_id == event_id,
            EventRegistration.id == registration_id,
            EventRegistration.status != "WAITLISTED",
            User.deleted_at.is_(None),
        )
        .options(selectinload(EventRegistration.volunteer).selectinload(User.profile))
        .options(
            selectinload(EventRegistration.session_attendance).selectinload(
                EventSessionAttendance.session
            )
        )
    )
