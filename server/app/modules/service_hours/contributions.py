import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from itertools import pairwise
from typing import Literal

from fastapi import HTTPException
from pydantic import AwareDatetime, BaseModel, Field, model_validator
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.coordinators.services.scope import role_exists
from app.modules.events.models import (
    Event,
    EventRegistration,
    EventSession,
    EventSessionAttendance,
)
from app.modules.service_hours.models import (
    CoordinatorServiceAction,
    CoordinatorServiceContribution,
    ServiceHourRecord,
)
from app.modules.users.models import User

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
    email: str = Field(min_length=1, max_length=255)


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
    event_ended: bool
    event_cancelled: bool
    user_id: uuid.UUID
    email: str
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


async def has_coordinator_contributions(db: AsyncSession, user_id: uuid.UUID) -> bool:
    return bool(
        await db.scalar(
            select(
                select(Contribution.id).where(Contribution.user_id == user_id).exists()
            )
        )
    )


async def coordinator_totals(
    db: AsyncSession, user_id: uuid.UUID, participation: Decimal
) -> tuple[Decimal, Decimal]:
    records = list(
        await db.scalars(
            select(Contribution).where(
                Contribution.user_id == user_id, Contribution.status == "VERIFIED"
            )
        )
    )
    windows = [window for record in records for window in contribution_windows(record)]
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


def append_history(db: AsyncSession, record: Contribution, actor_id: uuid.UUID) -> None:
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
            },
        )
    )


async def assign_contributor(
    db: AsyncSession, event: Event, email: str, actor_id: uuid.UUID
) -> Contribution:
    if not accepts_contributions(event.status, event.published_at, event.cancelled_at):
        raise HTTPException(
            409, "Contributors can only be added to published, uncancelled events."
        )
    user_id = await db.scalar(
        select(User.id).where(
            User.email == email.lower(),
            User.deleted_at.is_(None),
            or_(
                role_exists(User.id, "CLUSTER_COORDINATOR"),
                role_exists(User.id, "DZONGKHAG_COORDINATOR"),
            ),
        )
    )
    if user_id is None:
        raise HTTPException(404, "No active coordinator was found for that email.")
    existing = await db.scalar(
        select(Contribution).where(
            Contribution.event_id == event.id, Contribution.user_id == user_id
        )
    )
    if existing is not None:
        return existing
    record = Contribution(event_id=event.id, user_id=user_id)
    db.add(record)
    await db.flush()
    append_history(db, record, actor_id)
    await db.commit()
    return record


async def change_contribution(
    db: AsyncSession,
    event: Event,
    user_id: uuid.UUID,
    actor_id: uuid.UUID,
    data: ContributionSubmission | ContributionReview,
) -> Contribution:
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
    record.status, record.intervals, record.description, record.feedback = (
        status,
        intervals,
        description,
        feedback,
    )
    record.version += 1
    append_history(db, record, actor_id)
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
    statement = (
        select(
            Contribution,
            Event.title,
            User.email,
            Event.status,
            Event.published_at,
            Event.cancelled_at,
            Event.end_at,
        )
        .join(Event, Event.id == Contribution.event_id)
        .join(User, User.id == Contribution.user_id)
    )
    if event_id is not None:
        statement = statement.where(Contribution.event_id == event_id)
    if user_id is not None:
        statement = statement.where(Contribution.user_id == user_id)
    rows = (
        await db.execute(
            statement.order_by(Contribution.created_at.desc(), Contribution.id)
            .offset(offset)
            .limit(21)
        )
    ).all()
    page = rows[:20]
    versions = {row[0].id: row[0].version for row in page}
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
    return {
        "items": [
            {
                "event_id": record.event_id,
                "user_id": record.user_id,
                "event_title": title,
                "email": email,
                "status": record.status,
                "description": record.description,
                "event_ended": contribution_window_open(
                    event_status, published_at, cancelled_at, event_end
                ),
                "event_cancelled": cancelled_at is not None,
                "feedback": record.feedback,
                "intervals": record.intervals,
                "version": record.version,
                "hours": duration(contribution_windows(record)).quantize(
                    Decimal("0.01")
                ),
                "history": grouped.get(record.id, []),
            }
            for record, title, email, event_status, published_at, cancelled_at, event_end in page
        ],
        "has_next": len(rows) > 20,
    }
