import uuid
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from itertools import pairwise
from typing import Literal

from fastapi import HTTPException
from pydantic import AwareDatetime, BaseModel, Field, model_validator
from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.capture import capture
from app.modules.coordinators.services.scope import (
    area_scope,
    organization_scope,
    role_exists,
)
from app.modules.events.models import (
    Event,
    EventRegistration,
    EventSession,
    EventSessionAttendance,
)
from app.modules.notifications.schemas import NotificationSend
from app.modules.notifications.services.notifications import NotificationService
from app.modules.permissions.repositories import permission_users
from app.modules.service_hours.models import (
    CoordinatorServiceAction,
    CoordinatorServiceContribution,
    ServiceHourRecord,
)
from app.modules.users.models import User, UserProfile, UserStatus
from app.modules.users.repositories.users import display_name, undeleted_user_exists

Contribution = CoordinatorServiceContribution
Interval = tuple[datetime, datetime]


class TimeInterval(BaseModel):
    start: AwareDatetime
    end: AwareDatetime


class ContributionSubmission(BaseModel, str_strip_whitespace=True):
    version: int = Field(ge=1)
    description: str = Field(min_length=1, max_length=2000)
    intervals: list[TimeInterval] = Field(min_length=1, max_length=20)

    @model_validator(mode="after")
    def validate_intervals(self):
        items = sorted(self.intervals, key=lambda item: item.start)
        if any(
            item.start >= item.end or item.end > datetime.now(UTC) for item in items
        ):
            raise ValueError("Enter time ranges that have already ended.")
        if any(left.end > right.start for left, right in pairwise(items)):
            raise ValueError("Contribution time ranges must not overlap.")
        self.intervals = [
            TimeInterval(start=item.start.astimezone(UTC), end=item.end.astimezone(UTC))
            for item in items
        ]
        return self


class ContributionReview(BaseModel, str_strip_whitespace=True):
    version: int = Field(ge=1)
    decision: Literal["VERIFIED", "REJECTED", "CHANGES_REQUESTED"]
    feedback: str = Field(default="", max_length=2000)


class ContributorAssignment(BaseModel, str_strip_whitespace=True):
    user_id: uuid.UUID
    manages_event: bool | None = None


ContributionStatus = Literal[
    "ASSIGNED", "PENDING", "VERIFIED", "REJECTED", "CHANGES_REQUESTED"
]


class ContributionContent(BaseModel):
    status: ContributionStatus
    description: str | None
    feedback: str | None
    intervals: list[TimeInterval]


class ContributionHistory(ContributionContent):
    created_at: AwareDatetime
    actor_user_id: uuid.UUID
    version: int


class ContributionRead(ContributionContent):
    contribution_type: Literal["COORDINATOR_CONTRIBUTION"] = "COORDINATOR_CONTRIBUTION"
    event_id: uuid.UUID
    event_title: str
    manages_event: bool = False
    automatic_hours: Decimal | None = None
    event_ended: bool
    event_cancelled: bool
    user_id: uuid.UUID
    name: str
    version: int
    hours: Decimal
    history: list[ContributionHistory]


class ContributionPage(BaseModel):
    items: list[ContributionRead]
    has_next: bool


class ContributionReceipt(BaseModel):
    id: uuid.UUID
    version: int


def merge_windows(windows: list[Interval]) -> list[Interval]:
    merged: list[Interval] = []
    for start, end in sorted(windows):
        if start >= end:
            continue
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
        else:
            merged.append((start, end))
    return merged


def duration(windows: list[Interval]) -> Decimal:
    return sum(
        (Decimal(str((end - start).total_seconds())) / 3600 for start, end in windows),
        Decimal(0),
    )


def contribution_windows(record: Contribution) -> list[Interval]:
    return [
        (datetime.fromisoformat(item["start"]), datetime.fromisoformat(item["end"]))
        for item in record.intervals
    ]


def combined_hours(
    participation: Decimal,
    volunteer_windows: list[Interval],
    coordinator_windows: list[Interval],
) -> Decimal:
    unplaced_hours = max(Decimal(0), participation - duration(volunteer_windows))
    return unplaced_hours + duration(
        merge_windows(volunteer_windows + coordinator_windows)
    )


def creator_credit_requirements():
    # A present registration may still have an unresolved day in a multi-day event.
    roster = (
        select(EventRegistration.id)
        .where(
            EventRegistration.event_id == Event.id,
            EventRegistration.status == "REGISTERED",
            undeleted_user_exists(EventRegistration.volunteer_user_id),
        )
        .correlate(Event)
    )
    missing_day = (
        select(EventSession.id)
        .where(
            EventSession.event_id == Event.id,
            ~select(EventSessionAttendance.id)
            .where(
                EventSessionAttendance.event_session_id == EventSession.id,
                EventSessionAttendance.registration_id == EventRegistration.id,
                EventSessionAttendance.attendance_status.in_(("PRESENT", "ABSENT")),
                EventSessionAttendance.attendance_review_required.is_(False),
            )
            .correlate(EventSession, EventRegistration)
            .exists(),
        )
        .correlate(Event, EventRegistration)
        .exists()
    )
    return (
        Event.status.in_(CONTRIBUTION_EVENT_STATUSES),
        roster.where(EventRegistration.attendance_status == "PRESENT").exists(),
        ~roster.where(
            or_(
                EventRegistration.attendance_review_required.is_(True),
                EventRegistration.attendance_status == "NOT_MARKED",
                missing_day,
            )
        ).exists(),
        Event.published_at.is_not(None),
        Event.cancelled_at.is_(None),
        Event.end_at <= datetime.now(UTC),
        Event.service_hours > 0,
    )


def completed_creator_events(user_id: uuid.UUID):
    return (Event.created_by_user_id == user_id, *creator_credit_requirements())


async def creator_credit_eligible(db: AsyncSession, event_id: uuid.UUID) -> bool:
    return bool(
        await db.scalar(
            select(Event.id).where(Event.id == event_id, *creator_credit_requirements())
        )
    )


def verified_contributions():
    # A creator may also have a separately reviewed contribution for this event.
    return (
        select(Contribution)
        .join(Event, Event.id == Contribution.event_id)
        .where(
            Contribution.status == "VERIFIED",
            or_(
                Contribution.user_id != Event.created_by_user_id,
                and_(*creator_credit_requirements()),
            ),
        )
    )


def creator_credit_window(event_id, start, end, hours, session, remaining):
    available = remaining.get(event_id, hours)
    if session is not None:
        start, end = session.start_at, session.end_at
        available = min(available, session.service_hours)
    if start is None or available <= 0:
        return None
    credit_end = min(end, start + timedelta(hours=float(available)))
    interval = (start, credit_end)
    remaining[event_id] = remaining.get(event_id, hours) - duration([interval])
    return interval


async def creator_credit_windows(
    db: AsyncSession, user_id: uuid.UUID, event_ids: list[uuid.UUID] | None = None
) -> dict[uuid.UUID, list[Interval]]:
    statement = (
        select(
            Event.id, Event.start_at, Event.end_at, Event.service_hours, EventSession
        )
        .outerjoin(EventSession, EventSession.event_id == Event.id)
        .where(*completed_creator_events(user_id))
        .order_by(Event.id, EventSession.start_at)
    )
    if event_ids is not None:
        if not event_ids:
            return {}
        statement = statement.where(Event.id.in_(event_ids))
    rows = (await db.execute(statement)).all()
    windows: dict[uuid.UUID, list[Interval]] = {}
    remaining: dict[uuid.UUID, Decimal] = {}
    for event_id, start, end, hours, session in rows:
        interval = creator_credit_window(
            event_id, start, end, hours, session, remaining
        )
        if interval is not None:
            windows.setdefault(event_id, []).append(interval)
    return windows


async def has_coordinator_contributions(db: AsyncSession, user_id: uuid.UUID) -> bool:
    return bool(
        await db.scalar(
            select(
                or_(
                    select(Contribution.id)
                    .where(Contribution.user_id == user_id)
                    .exists(),
                    select(Event.id).where(*completed_creator_events(user_id)).exists(),
                )
            )
        )
    )


async def coordinator_totals(
    db: AsyncSession, user_id: uuid.UUID, participation: Decimal
) -> tuple[Decimal, Decimal]:
    records = list(
        await db.scalars(
            verified_contributions().where(Contribution.user_id == user_id)
        )
    )
    windows = [window for record in records for window in contribution_windows(record)]
    for event_windows in (await creator_credit_windows(db, user_id)).values():
        windows.extend(event_windows)
    if not participation:
        hours = duration(merge_windows(windows)).quantize(Decimal("0.01"))
        return hours, hours

    credits = (
        await db.execute(
            select(
                Event.start_at,
                EventRegistration.check_in_at,
                ServiceHourRecord.hours,
                ServiceHourRecord.registration_id,
                ServiceHourRecord.source,
            )
            .select_from(Event)
            .join(EventRegistration, EventRegistration.event_id == Event.id)
            .join(
                ServiceHourRecord,
                ServiceHourRecord.registration_id == EventRegistration.id,
            )
            .where(
                ServiceHourRecord.volunteer_user_id == user_id,
                ServiceHourRecord.status == "VERIFIED",
            )
        )
    ).all()
    sessions = (
        await db.execute(
            select(
                EventSessionAttendance.registration_id,
                EventSession.start_at,
                EventSession.service_hours,
            )
            .select_from(EventSessionAttendance)
            .join(
                EventSession, EventSession.id == EventSessionAttendance.event_session_id
            )
            .join(
                ServiceHourRecord,
                ServiceHourRecord.registration_id
                == EventSessionAttendance.registration_id,
            )
            .where(
                ServiceHourRecord.volunteer_user_id == user_id,
                ServiceHourRecord.status == "VERIFIED",
                ServiceHourRecord.source == "EVENT_CREDIT",
                EventSessionAttendance.attendance_status == "PRESENT",
            )
        )
    ).all()
    session_totals: dict[uuid.UUID, Decimal] = {}
    for registration_id, _, hours in sessions:
        session_totals[registration_id] = (
            session_totals.get(registration_id, Decimal(0)) + hours
        )
    session_ids = {
        registration_id
        for _, _, hours, registration_id, _ in credits
        if session_totals.get(registration_id) == hours
    }
    credited_windows = [
        (anchor, anchor + timedelta(hours=float(hours)))
        for start, check_in, hours, registration_id, source in credits
        if registration_id not in session_ids
        and (anchor := (check_in if source == "CHECK_IN_OUT" else start) or check_in)
        is not None
    ]
    credited_windows.extend(
        (start, start + timedelta(hours=float(hours)))
        for registration_id, start, hours in sessions
        if registration_id in session_ids
    )
    return duration(merge_windows(windows)).quantize(Decimal("0.01")), combined_hours(
        participation, credited_windows, windows
    ).quantize(Decimal("0.01"))


def _audit_state(record: Contribution) -> dict[str, str | bool | int]:
    return {
        "status": record.status,
        "version": record.version,
        "manages_event": record.manages_event,
        "hours": format(duration(contribution_windows(record)), ".2f"),
        "interval_count": len(record.intervals),
    }


async def append_history(
    db: AsyncSession,
    record: Contribution,
    actor_id: uuid.UUID,
    *,
    action: str,
    before: dict[str, str | bool | int] | None = None,
) -> None:
    db.add(
        CoordinatorServiceAction(
            contribution_id=record.id,
            actor_user_id=actor_id,
            status=record.status,
            version=record.version,
            snapshot={
                "description": record.description,
                "feedback": record.feedback,
                "intervals": record.intervals,
                "manages_event": record.manages_event,
            },
        )
    )
    await capture(
        db,
        actor_user_id=actor_id,
        action=action,
        entity_type="coordinator_service_contribution",
        entity_id=record.id,
        changes={"before": before, "after": _audit_state(record)},
    )


async def _tell_contributor(
    db: AsyncSession, event: Event, record: Contribution, actor_id: uuid.UUID
) -> None:
    if record.user_id == actor_id:
        return
    manages = record.manages_event
    await NotificationService(db).send(
        NotificationSend(
            type="EVENT_TEAM_ADDED",
            category="EVENT",
            title="You were added to an event team",
            body=f'You can now help manage "{event.title}".'
            if manages
            else f'You were added as a contributor to "{event.title}". After it ends, you can submit your hours.',
            recipient_ids=[record.user_id],
            channels=["IN_APP"],
            # Contributors who do not manage the event cannot open its page.
            action_path=f"/dashboard/events/{event.id}"
            if manages
            else "/dashboard/volunteer-progress",
            idempotency_key=f"event-team:{record.id}:{record.version}",
        )
    )


async def _tell_removed_manager(
    db: AsyncSession, event: Event, record: Contribution, actor_id: uuid.UUID
) -> None:
    if record.user_id == actor_id:
        return
    await NotificationService(db).send(
        NotificationSend(
            type="EVENT_TEAM_REMOVED",
            category="EVENT",
            title="You no longer manage an event",
            body=f'You can no longer manage "{event.title}". You can still submit hours for the work you did.',
            recipient_ids=[record.user_id],
            channels=["IN_APP"],
            action_path="/dashboard/volunteer-progress",
            idempotency_key=f"event-team:{record.id}:{record.version}",
        )
    )


async def _tell_hours_reviewers(
    db: AsyncSession, event: Event, record: Contribution
) -> None:
    """The people running the event, or admins when none of them can verify hours."""
    can_verify = permission_users("hours.verify")
    team = select(Contribution.user_id).where(
        Contribution.event_id == event.id, Contribution.manages_event.is_(True)
    )
    reviewers = select(User.id).where(
        User.status == UserStatus.ACTIVE,
        User.deleted_at.is_(None),
        User.id != record.user_id,
        User.id.in_(can_verify),
    )
    people = list(
        await db.scalars(
            reviewers.where(
                or_(User.id == event.created_by_user_id, User.id.in_(team))
            ).limit(500)
        )
    ) or list(
        await db.scalars(
            reviewers.where(User.id.in_(permission_users("events.manage_all"))).limit(
                500
            )
        )
    )
    if not people:
        return
    await NotificationService(db).send(
        NotificationSend(
            type="CONTRIBUTION_SUBMITTED",
            category="EVENT",
            title="Coordinator hours to review",
            body=f'A coordinator submitted their hours for "{event.title}". Open the event to review them.',
            recipient_ids=people,
            channels=["IN_APP"],
            action_path=f"/dashboard/events/{event.id}",
            idempotency_key=f"contribution:{record.id}:{record.version}",
        )
    )


HOURS_DECISIONS = {
    "VERIFIED": ("Your hours were verified", "were verified."),
    "CHANGES_REQUESTED": (
        "Changes requested on your hours",
        "need changes. Read the feedback, then submit them again.",
    ),
    "REJECTED": (
        "Your hours were not accepted",
        "were not accepted. Open VMIS to read the feedback.",
    ),
}


async def _tell_hours_decision(
    db: AsyncSession, event: Event, record: Contribution
) -> None:
    title, outcome = HOURS_DECISIONS[record.status]
    await NotificationService(db).send(
        NotificationSend(
            type=f"CONTRIBUTION_{record.status}",
            category="EVENT",
            title=title,
            body=f'Your hours for "{event.title}" {outcome}',
            recipient_ids=[record.user_id],
            # Good news needs no action, so it does not use an email.
            channels=["IN_APP"] if record.status == "VERIFIED" else ["IN_APP", "EMAIL"],
            action_path="/dashboard/volunteer-progress",
            idempotency_key=f"contribution:{record.id}:{record.version}",
        )
    )


async def assign_contributor(
    db: AsyncSession,
    event: Event,
    user_id: uuid.UUID,
    actor_id: uuid.UUID,
    *,
    manages_event: bool | None = None,
) -> Contribution:
    if manages_event is not False and not accepts_contributions(
        event.status, event.published_at, event.cancelled_at
    ):
        raise HTTPException(
            409, "Contributors can only be added to published, uncancelled events."
        )
    candidate = select(User.id).where(
        User.id == user_id,
        User.deleted_at.is_(None),
        User.status == UserStatus.ACTIVE,
    )
    if manages_event is None:
        candidate = candidate.where(
            or_(
                role_exists(User.id, "CLUSTER_COORDINATOR"),
                role_exists(User.id, "DZONGKHAG_COORDINATOR"),
            )
        )
    if await db.scalar(candidate) is None:
        raise HTTPException(404, "That person is not an active coordinator.")
    if manages_event is True and not await db.scalar(
        select(or_(organization_scope(user_id).exists(), area_scope(user_id).exists()))
    ):
        raise HTTPException(404, "That person has no active coordinator assignment.")
    existing = await db.scalar(
        select(Contribution)
        .where(Contribution.event_id == event.id, Contribution.user_id == user_id)
        .with_for_update()
    )
    if manages_event is not None and user_id == event.created_by_user_id:
        raise HTTPException(409, "The event creator already coordinates this event.")
    if manages_event and (existing is None or not existing.manages_event):
        from app.modules.events.services.scheduling import schedule_conflict

        await db.refresh(event, attribute_names=["sessions"])
        conflict = await schedule_conflict(
            db, event.id, event, user_id, personal=user_id == actor_id
        )
        if conflict:
            raise HTTPException(409, conflict)
    if existing is not None:
        if manages_event is not None and existing.manages_event != manages_event:
            before = _audit_state(existing)
            existing.manages_event = manages_event
            existing.version += 1
            await append_history(
                db,
                existing,
                actor_id,
                before=before,
                action="EVENT_MANAGEMENT_GRANTED"
                if manages_event
                else "EVENT_MANAGEMENT_REVOKED",
            )
            if manages_event:
                await _tell_contributor(db, event, existing, actor_id)
            else:
                await _tell_removed_manager(db, event, existing, actor_id)
            await db.commit()
        return existing
    if manages_event is False:
        raise HTTPException(404, "Event coordinator not found.")
    # Callers hold the event row lock, as registration does, so this cannot race.
    if await db.scalar(
        select(
            select(EventRegistration.id)
            .where(
                EventRegistration.event_id == event.id,
                EventRegistration.volunteer_user_id == user_id,
                EventRegistration.status.in_(("REGISTERED", "WAITLISTED")),
            )
            .exists()
        )
    ):
        raise HTTPException(
            409,
            "This coordinator is registered as a participant. "
            "They need to withdraw before joining the event team.",
        )
    record = Contribution(
        event_id=event.id, user_id=user_id, manages_event=bool(manages_event)
    )
    db.add(record)
    await db.flush()
    await append_history(db, record, actor_id, action="CONTRIBUTOR_ASSIGNED")
    await _tell_contributor(db, event, record, actor_id)
    await db.commit()
    return record


async def change_contribution(
    db: AsyncSession,
    event: Event,
    user_id: uuid.UUID,
    actor_id: uuid.UUID,
    data: ContributionSubmission | ContributionReview,
    on_verified: Callable[[AsyncSession, uuid.UUID], Awaitable[None]] | None = None,
) -> Contribution:
    """Submit or review a contribution.

    ``on_verified`` runs in the same transaction after a reviewer verifies the
    hours, so recognition that depends on them is committed atomically.
    """
    record = await db.scalar(
        select(Contribution)
        .where(
            Contribution.event_id == event.id,
            Contribution.user_id == user_id,
        )
        .with_for_update()
    )
    if record is None:
        raise HTTPException(404, "Coordinator contribution not found.")
    if isinstance(data, ContributionReview) and actor_id == user_id:
        raise HTTPException(403, "Another reviewer must review your contribution.")
    if not contribution_window_open(
        event.status, event.published_at, event.cancelled_at, event.end_at
    ):
        raise HTTPException(
            409, "Contributions require a published, uncancelled event that has ended."
        )
    description: str | None
    if isinstance(data, ContributionSubmission):
        if actor_id != user_id:
            raise HTTPException(403, "Only the contributor can submit these hours.")
        status = "PENDING"
        intervals = [item.model_dump(mode="json") for item in data.intervals]
        description = data.description
        feedback = None
        allowed = {"ASSIGNED", "CHANGES_REQUESTED"}
    else:
        status, intervals, description = (
            data.decision,
            record.intervals,
            record.description,
        )
        feedback = data.feedback or None
        if status != "VERIFIED" and not feedback:
            raise HTTPException(422, "Provide feedback for this decision.")
        allowed = {"PENDING"}
    if record.version == data.version + 1 and (
        record.status,
        record.intervals,
        record.description,
        record.feedback,
    ) == (status, intervals, description, feedback):
        last_actor = await db.scalar(
            select(CoordinatorServiceAction.actor_user_id).where(
                CoordinatorServiceAction.contribution_id == record.id,
                CoordinatorServiceAction.version == record.version,
            )
        )
        if last_actor == actor_id:
            return record
    if record.version != data.version or record.status not in allowed:
        raise HTTPException(
            409, "This contribution has changed. Reload it before trying again."
        )
    before = _audit_state(record)
    record.status, record.intervals, record.description, record.feedback = (
        status,
        intervals,
        description,
        feedback,
    )
    record.version += 1
    if isinstance(data, ContributionSubmission):
        action = (
            "CONTRIBUTION_RESUBMITTED"
            if before["status"] == "CHANGES_REQUESTED"
            else "CONTRIBUTION_SUBMITTED"
        )
    else:
        action = f"CONTRIBUTION_{status}"
    await append_history(db, record, actor_id, action=action, before=before)
    if status == "VERIFIED" and on_verified is not None:
        await db.flush()
        await on_verified(db, user_id)
    if isinstance(data, ContributionSubmission):
        await _tell_hours_reviewers(db, event, record)
    else:
        await _tell_hours_decision(db, event, record)
    await db.commit()
    return record


CONTRIBUTION_EVENT_STATUSES = frozenset({"OPEN", "FULL", "COMPLETED", "ARCHIVED"})


def accepts_contributions(
    status: str, published_at: datetime | None, cancelled_at: datetime | None
) -> bool:
    return (
        status in CONTRIBUTION_EVENT_STATUSES
        and published_at is not None
        and cancelled_at is None
    )


def contribution_window_open(
    status: str,
    published_at: datetime | None,
    cancelled_at: datetime | None,
    end_at: datetime | None,
) -> bool:
    return (
        accepts_contributions(status, published_at, cancelled_at)
        and end_at is not None
        and end_at <= datetime.now(UTC)
    )


async def contribution_view(
    db: AsyncSession, event_id: uuid.UUID | None, user_id: uuid.UUID | None, offset: int
):
    statement = select(
        Contribution,
        Event,
        display_name(),
    ).select_from(Event)
    if user_id is not None:
        statement = (
            statement.outerjoin(
                Contribution,
                and_(
                    Contribution.event_id == Event.id, Contribution.user_id == user_id
                ),
            )
            .join(User, User.id == user_id)
            .outerjoin(UserProfile, UserProfile.user_id == User.id)
            .where(
                or_(
                    Contribution.id.is_not(None),
                    and_(*completed_creator_events(user_id)),
                )
            )
        )
    else:
        statement = (
            statement.join(Contribution, Contribution.event_id == Event.id)
            .join(User, User.id == Contribution.user_id)
            .outerjoin(UserProfile, UserProfile.user_id == User.id)
        )
    if event_id is not None:
        statement = statement.where(Event.id == event_id)
    rows = (
        await db.execute(
            statement.order_by(
                func.coalesce(Contribution.created_at, Event.end_at).desc(),
                Event.id,
                Contribution.id,
            )
            .offset(offset)
            .limit(21)
        )
    ).all()
    page = rows[:20]
    versions = {
        record.id: record.version for record, _, _ in page if record is not None
    }
    actions = list(
        await db.scalars(
            select(CoordinatorServiceAction)
            .where(CoordinatorServiceAction.contribution_id.in_(versions))
            .order_by(CoordinatorServiceAction.version)
        )
    )
    grouped: dict[uuid.UUID, list] = {}
    for action in actions:
        if action.version > versions[action.contribution_id]:
            continue
        grouped.setdefault(action.contribution_id, []).append(
            {
                "status": action.status,
                "created_at": action.created_at,
                "actor_user_id": action.actor_user_id,
                "version": action.version,
                **action.snapshot,
            }
        )
    creator_windows = (
        await creator_credit_windows(db, user_id, [event.id for _, event, _ in page])
        if user_id is not None
        else {}
    )
    items = []
    for record, event, name in page:
        contributor_id = record.user_id if record is not None else user_id
        ended = contribution_window_open(
            event.status, event.published_at, event.cancelled_at, event.end_at
        )
        windows = creator_windows.get(event.id)
        automatic_hours = (
            duration(merge_windows(windows)).quantize(Decimal("0.01"))
            if windows
            else None
        )
        items.append(
            {
                "event_id": event.id,
                "user_id": contributor_id,
                "event_title": event.title,
                "name": name,
                "status": record.status if record is not None else "VERIFIED",
                "manages_event": record.manages_event if record is not None else False,
                "automatic_hours": automatic_hours,
                "description": record.description
                if record is not None
                else "Event coordinator credit",
                "event_ended": ended,
                "event_cancelled": event.cancelled_at is not None,
                "feedback": record.feedback if record is not None else None,
                "intervals": record.intervals if record is not None else [],
                "version": record.version if record is not None else 0,
                "hours": duration(contribution_windows(record)).quantize(
                    Decimal("0.01")
                )
                if record is not None
                else (automatic_hours or Decimal(0)),
                "history": grouped.get(record.id, []) if record is not None else [],
            }
        )
    return {"items": items, "has_next": len(rows) > 20}
