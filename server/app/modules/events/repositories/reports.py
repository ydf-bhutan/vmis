import uuid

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

from app.modules.coordinators.services.scope import (
    area_scope,
    organization_scope,
    role_exists,
)
from app.modules.event_types.models.event_type import EventType
from app.modules.events.models import (
    Event,
    EventDzongkhag,
    EventOrganization,
    EventRegistration,
    EventReport,
    EventReportFile,
)
from app.modules.events.repositories.access import co_managed_event, managed_event
from app.modules.users.models import GenderCode, User, UserProfile
from app.shared import PaginationParams
from app.shared.responses import paginate_mappings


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
