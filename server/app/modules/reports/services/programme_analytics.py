"""Programme analytics calculated from live, permission-scoped records."""

from datetime import date
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import (
    Date,
    Uuid,
    and_,
    case,
    cast,
    column,
    func,
    or_,
    select,
    table,
)
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.coordinators.services.scope import area_scope, organization_scope
from app.modules.event_types.models.event_type import EventType
from app.modules.events.models import Event, EventOrganization, EventRegistration
from app.modules.events.services import event_access as event_access_service
from app.modules.events.services import event_drafts as event_drafts_service
from app.modules.events.services import event_feedback as event_feedback_service
from app.modules.locations.models import Location, LocationType
from app.modules.onboarding.services.common import WorkflowActor
from app.modules.organizations.models import Organization
from app.modules.reports.models import ProgrammeReport
from app.modules.reports.schemas.programme import (
    ProgrammeAnalytics,
    ProgrammeAnalyticsQuery,
    ProgrammeEvent,
    ProgrammeTrend,
)
from app.modules.reports.services import programme
from app.modules.reports.services.scope import programme_view_role
from app.modules.reports.services.yvia_evidence import programme_organizations
from app.modules.service_hours.models import ServiceHourRecord
from app.modules.service_hours.services.admin_credit import counts_toward_hours
from app.modules.users.models import User, UserStatus

REPORTING_AREAS = table(
    "event_reporting_dzongkhags", column("event_id", Uuid), column("dzongkhag_id", Uuid)
)
DAY = cast(func.timezone("Asia/Thimphu", Event.start_at), Date)
STATUS = case(
    (and_(Event.status == "OPEN", Event.end_at <= func.now()), "COMPLETED"),
    else_=Event.status,
)
CONFIRMED = EventRegistration.status == "REGISTERED"
UNRESOLVED = (
    EventRegistration.attendance_review_required
    & ~EventRegistration.attendance_review_resolved
)
PRESENT = CONFIRMED & ~UNRESOLVED & (EventRegistration.attendance_status == "PRESENT")
ABSENT = CONFIRMED & ~UNRESOLVED & (EventRegistration.attendance_status == "ABSENT")


def event_scope(actor: WorkflowActor):
    actor.require("reports.read")
    # Drafts are private to their creator, so programme analytics never include them.
    published = Event.status != "DRAFT"
    if programme_view_role(actor) == "ADMIN":
        return published
    return published & or_(
        Event.id.in_(
            select(EventOrganization.event_id).where(
                EventOrganization.organization_id.in_(organization_scope(actor.user_id))
            )
        ),
        Event.id.in_(
            select(REPORTING_AREAS.c.event_id).where(
                REPORTING_AREAS.c.dzongkhag_id.in_(area_scope(actor.user_id))
            )
        ),
    )


async def visible_event_ids(db, actor: WorkflowActor, event_ids: set[UUID]) -> set[str]:
    if not event_ids:
        return set()
    return {
        str(value)
        for value in await db.scalars(
            select(Event.id).where(Event.id.in_(event_ids), event_scope(actor))
        )
    }


def _events(actor: WorkflowActor, filters: ProgrammeAnalyticsQuery):
    conditions = [event_scope(actor), DAY.between(filters.date_from, filters.date_to)]
    if filters.organization_id:
        conditions.append(
            Event.id.in_(
                select(EventOrganization.event_id).where(
                    EventOrganization.organization_id == filters.organization_id
                )
            )
        )
    if filters.dzongkhag_id:
        conditions.append(
            Event.id.in_(
                select(REPORTING_AREAS.c.event_id).where(
                    REPORTING_AREAS.c.dzongkhag_id == filters.dzongkhag_id
                )
            )
        )
    if filters.event_type_id:
        conditions.append(Event.event_type_id == filters.event_type_id)
    if filters.event_status:
        conditions.append(STATUS == filters.event_status)
    return (
        select(
            Event.id,
            Event.title,
            Event.capacity,
            DAY.label("day"),
            STATUS.label("status"),
        )
        .where(*conditions)
        .cte("programme_events")
    )


def _turnout(events):
    return (
        select(
            events.c.id,
            func.count().filter(CONFIRMED).label("confirmed"),
            func.count()
            .filter(EventRegistration.status == "WAITLISTED")
            .label("waitlisted"),
            func.count().filter(PRESENT).label("present"),
            func.count().filter(ABSENT).label("absent"),
            func.count().filter(CONFIRMED & UNRESOLVED).label("pending_review"),
        )
        .select_from(
            events.outerjoin(
                EventRegistration, EventRegistration.event_id == events.c.id
            )
        )
        .group_by(events.c.id)
        .cte("programme_turnout")
    )


async def event_rows(db, actor, filters, pagination, *, demand=False):
    events = _events(actor, filters)
    turnout = _turnout(events)
    statement = select(events, *list(turnout.c)[1:]).join(
        turnout, turnout.c.id == events.c.id
    )
    if demand:
        statement = statement.where(events.c.status == "COMPLETED")
    if demand or filters.event_order == "demand":
        statement = statement.order_by(
            (events.c.status == "COMPLETED").desc(),
            turnout.c.waitlisted.desc(),
            (turnout.c.confirmed >= events.c.capacity).desc().nulls_last(),
            (
                turnout.c.present
                * 1.0
                / func.nullif(turnout.c.present + turnout.c.absent, 0)
            )
            .asc()
            .nulls_last(),
        )
    elif filters.event_order == "review":
        statement = statement.order_by(turnout.c.pending_review.desc())
    statement = statement.order_by(events.c.day.desc(), events.c.id)
    rows = (
        await db.execute(
            statement.offset(pagination.offset).limit(pagination.page_size)
        )
    ).mappings()
    return [ProgrammeEvent(**row) for row in rows]


async def add_event_links(db, actor, rows, *, feedback=False):
    if "events.read" not in actor.permissions:
        return
    admin = "events.manage_all" in actor.permissions
    review = "events.approve" in actor.permissions
    for row in rows:
        event = await event_drafts_service.get_event(db, row.id)
        if event is None:
            continue
        try:
            await event_access_service.require_event_visible(
                db, event, actor.user_id, is_admin=admin, can_review=review
            )
        except HTTPException as exc:
            if exc.status_code != 404:
                raise
            continue
        row.event_href = f"/dashboard/events/{row.id}"
        if "registrations.read" in actor.permissions:
            row.attendance_href = f"{row.event_href}/participants"
        if not feedback:
            continue
        summary = await event_feedback_service.event_feedback_summary(db, event)
        row.feedback_responses = summary.total_responses
        excerpt = next(
            (
                question.text_answers[0]
                for question in summary.questions.values()
                if question.text_answers
            ),
            None,
        )
        if excerpt:
            row.feedback_excerpt = excerpt[:200] + ("…" if len(excerpt) > 200 else "")
        overall = summary.ratings.get("00000000-0000-4000-8000-000000000001")
        if overall and len(overall.distribution) == 5:
            row.rating = overall.average
            row.rating_responses = sum(overall.distribution)


async def options(db: AsyncSession, actor: WorkflowActor):
    role = programme_view_role(actor)
    areas = (
        select(Location.id, Location.name.label("label"))
        .join(LocationType, Location.location_type_id == LocationType.id)
        .where(LocationType.code == "DZONGKHAG", Location.is_active)
    )
    orgs = (
        select(Organization).where(Organization.status == "ACTIVE")
        if role == "ADMIN"
        else programme_organizations(actor)
    ).with_only_columns(Organization.id, Organization.name.label("label"))
    if role != "ADMIN":
        areas = areas.where(Location.id.in_(area_scope(actor.user_id)))
    types = select(EventType.id, EventType.name.label("label")).where(
        EventType.is_active
    )
    return {
        key: [
            dict(row) for row in (await db.execute(stmt.order_by("label"))).mappings()
        ]
        for key, stmt in (
            ("organizations", orgs),
            ("dzongkhags", areas),
            ("event_types", types),
        )
    }


async def _comparison(db, filters, role, available, events, turnout):
    district = role == "ADMIN"
    owners = available["dzongkhags" if district else "organizations"]
    filter_id = filters.dzongkhag_id if district else filters.organization_id
    if filter_id:
        owners = [owner for owner in owners if owner["id"] == filter_id]
    if not district and filters.dzongkhag_id:
        locations = (
            select(Location.id)
            .where(Location.id == filters.dzongkhag_id)
            .cte("comparison_locations", recursive=True)
        )
        locations = locations.union(
            select(Location.id).join(locations, Location.parent_id == locations.c.id)
        )
        resident_ids = set(
            await db.scalars(
                select(Organization.id).where(
                    Organization.location_id.in_(select(locations.c.id))
                )
            )
        )
        owners = [owner for owner in owners if owner["id"] in resident_ids]
    association = REPORTING_AREAS if district else EventOrganization.__table__
    owner_id = association.c.dzongkhag_id if district else association.c.organization_id
    statement = (
        select(
            owner_id,
            func.count().label("events"),
            func.sum(turnout.c.present).label("present"),
            func.sum(turnout.c.absent).label("absent"),
        )
        .select_from(
            association.join(events, events.c.id == association.c.event_id).join(
                turnout, turnout.c.id == events.c.id
            )
        )
        .where(
            events.c.status == "COMPLETED",
            owner_id.in_([owner["id"] for owner in owners]),
        )
        .group_by(owner_id)
    )
    counts = {row[0]: dict(row._mapping) for row in await db.execute(statement)}
    return [
        {
            "id": owner["id"],
            "label": owner["label"],
            **{
                k: counts.get(owner["id"], {}).get(k, 0)
                for k in ("events", "present", "absent")
            },
        }
        for owner in owners
    ]


async def _submission_count(db, actor, filters):
    if "ADMIN" in actor.roles and "reports.receive_all" in actor.permissions:
        view, status, label = "admin", "WITH_ADMIN", "Reports received"
    elif (
        "DZONGKHAG_COORDINATOR" in actor.roles
        and "reports.receive_district" in actor.permissions
    ):
        view, status, label = (
            "district",
            "WITH_DZONGKHAG",
            "Reports awaiting forwarding",
        )
    else:
        return None
    # Programme submissions cover a period and have no event type relationship.
    if filters.event_type_id:
        return None
    statement = (
        select(func.count())
        .select_from(ProgrammeReport)
        .where(
            programme.visibility(actor, view),
            ProgrammeReport.status == status,
            ProgrammeReport.date_from <= filters.date_to,
            ProgrammeReport.date_to >= filters.date_from,
        )
    )
    if filters.organization_id:
        statement = statement.where(
            ProgrammeReport.organization_id == filters.organization_id
        )
    if filters.dzongkhag_id:
        statement = statement.where(
            ProgrammeReport.dzongkhag_id == filters.dzongkhag_id
        )
    return {
        "label": label,
        "count": await db.scalar(statement),
        "href": "/dashboard/reports/documents",
    }


async def overview(db, actor, filters, pagination) -> ProgrammeAnalytics:
    role = programme_view_role(actor)
    available = await options(db, actor)
    for key, value in (
        ("organizations", filters.organization_id),
        ("dzongkhags", filters.dzongkhag_id),
        ("event_types", filters.event_type_id),
    ):
        if value is not None and all(item["id"] != value for item in available[key]):
            raise HTTPException(404, "The selected report filter is unavailable.")

    events = _events(actor, filters)
    turnout = _turnout(events)
    completed = select(events.c.id).where(events.c.status == "COMPLETED")
    months = cast(func.date_trunc("month", events.c.day), Date)
    trend_rows = (
        await db.execute(
            select(
                months.label("month"),
                func.count().label("events"),
                func.sum(turnout.c.present).label("attendance"),
            )
            .select_from(events.join(turnout, turnout.c.id == events.c.id))
            .where(events.c.status == "COMPLETED")
            .group_by(months)
            .order_by(months)
        )
    ).mappings()
    trend_by_month = {row["month"]: dict(row) for row in trend_rows}
    trend = []
    month = filters.date_from.replace(day=1)
    while month <= filters.date_to:
        trend.append(
            trend_by_month.get(month, {"month": month, "events": 0, "attendance": 0})
        )
        month = date(month.year + (month.month == 12), month.month % 12 + 1, 1)

    totals = (
        (
            await db.execute(
                select(
                    func.coalesce(func.sum(turnout.c.present), 0).label("present"),
                    func.coalesce(func.sum(turnout.c.absent), 0).label("absent"),
                    func.coalesce(func.sum(turnout.c.pending_review), 0).label(
                        "pending_review"
                    ),
                ).where(turnout.c.id.in_(completed))
            )
        )
        .mappings()
        .one()
    )
    active = new_volunteers = None
    if role == "ADMIN" and not (
        filters.organization_id or filters.dzongkhag_id or filters.event_type_id
    ):
        volunteers = User.deleted_at.is_(None) & User.volunteer_enrolled_at.is_not(None)
        active, new_volunteers = (
            await db.execute(
                select(
                    func.count().filter(
                        volunteers & (User.status == UserStatus.ACTIVE)
                    ),
                    func.count().filter(
                        volunteers
                        & cast(
                            func.timezone("Asia/Thimphu", User.volunteer_enrolled_at),
                            Date,
                        ).between(filters.date_from, filters.date_to)
                    ),
                )
            )
        ).one()

    rows = await event_rows(db, actor, filters, pagination)
    await add_event_links(db, actor, rows, feedback=True)
    return ProgrammeAnalytics(
        options=available,
        role=role,
        trend=[ProgrammeTrend.model_validate(row) for row in trend],
        events=rows,
        total_events=await db.scalar(select(func.count()).select_from(events)),
        completed_events=sum(row["events"] for row in trend),
        unique_volunteers=await db.scalar(
            select(
                func.count(func.distinct(EventRegistration.volunteer_user_id))
            ).where(
                PRESENT,
                EventRegistration.event_id.in_(completed),
                EventRegistration.participation_basis == "VOLUNTEER",
            )
        ),
        verified_hours=await db.scalar(
            select(func.coalesce(func.sum(ServiceHourRecord.hours), 0))
            .join(Event, Event.id == ServiceHourRecord.event_id)
            .where(
                ServiceHourRecord.status == "VERIFIED",
                ServiceHourRecord.event_id.in_(completed),
                counts_toward_hours(
                    ServiceHourRecord.volunteer_user_id, Event.start_at
                ),
            )
        ),
        present=totals["present"],
        absent=totals["absent"],
        pending_review=totals["pending_review"],
        active_volunteers=active,
        new_volunteers=new_volunteers,
        comparison=await _comparison(db, filters, role, available, events, turnout)
        if role != "CLUSTER_COORDINATOR"
        else [],
        submissions=await _submission_count(db, actor, filters),
    )
