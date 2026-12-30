"""Bounded, staff-visible event experience for an authorized portfolio."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel
from sqlalchemy import Select, and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.events.models import Event, EventRegistration
from app.modules.onboarding.services.common import WorkflowActor
from app.modules.service_hours.contributions import (
    contribution_windows,
    creator_credit_windows,
    duration,
    merge_windows,
)
from app.modules.service_hours.models import (
    CoordinatorServiceContribution,
    ServiceHourRecord,
)
from app.shared import PaginationMeta, PaginationParams


class EventExperience(BaseModel):
    event_id: uuid.UUID
    title: str
    start_at: datetime | None
    timezone_name: str
    event_status: str
    registration_status: str | None = None
    attendance_status: str | None = None
    attendance_review_required: bool = False
    contribution_status: str | None = None
    event_creator: bool = False
    hours_status: str | None = None
    verified_hours: Decimal | None = None


async def list_experience(
    db: AsyncSession,
    actor: WorkflowActor,
    user_id: uuid.UUID,
    kind: Literal["participated", "coordinated"],
    pagination: PaginationParams,
    search: str | None,
) -> tuple[list[EventExperience], PaginationMeta]:
    actor.require("hours.read_others")
    statement: (
        Select[tuple[EventRegistration, Event, ServiceHourRecord]]
        | Select[tuple[CoordinatorServiceContribution, Event]]
    )
    if kind == "participated":
        statement = (
            select(EventRegistration, Event, ServiceHourRecord)
            .join(Event, Event.id == EventRegistration.event_id)
            .outerjoin(
                ServiceHourRecord,
                ServiceHourRecord.registration_id == EventRegistration.id,
            )
            .where(EventRegistration.volunteer_user_id == user_id)
        )
    else:
        statement = (
            select(CoordinatorServiceContribution, Event)
            .select_from(Event)
            .outerjoin(
                CoordinatorServiceContribution,
                and_(
                    CoordinatorServiceContribution.event_id == Event.id,
                    CoordinatorServiceContribution.user_id == user_id,
                ),
            )
            .where(
                # A draft is unfinished and private to its creator, not experience.
                Event.status != "DRAFT",
                or_(
                    Event.created_by_user_id == user_id,
                    CoordinatorServiceContribution.id.is_not(None),
                ),
            )
        )
    # A portfolio grant is not permission to expose restricted events managed by others.
    if "events.manage_all" not in actor.permissions:
        statement = statement.where(Event.created_by_user_id == actor.user_id)
    if search and search.strip():
        term = (
            search.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        )
        statement = statement.where(Event.title.ilike(f"%{term}%", escape="\\"))
    total = await db.scalar(select(func.count()).select_from(statement.subquery())) or 0
    statement = statement.order_by(Event.start_at.desc().nullslast(), Event.id.desc())
    rows = (
        await db.execute(
            statement.offset(pagination.offset).limit(pagination.page_size)
        )
    ).all()
    creator_windows = (
        await creator_credit_windows(db, user_id, [row[1].id for row in rows])
        if kind == "coordinated"
        else {}
    )
    items = []
    for row in rows:
        record, event = row[0], row[1]
        if kind == "participated":
            hours = row[2]
            items.append(
                EventExperience(
                    event_id=event.id,
                    title=event.title,
                    start_at=event.start_at,
                    timezone_name=event.timezone_name,
                    event_status=event.status,
                    registration_status=record.status,
                    attendance_status=record.attendance_status,
                    attendance_review_required=record.attendance_review_required,
                    hours_status=hours.status if hours else None,
                    verified_hours=hours.hours
                    if hours and hours.status == "VERIFIED"
                    else None,
                )
            )
        else:
            credited_windows = creator_windows.get(event.id, [])
            if (
                record
                and record.status == "VERIFIED"
                and (event.created_by_user_id != user_id or credited_windows)
            ):
                credited_windows = credited_windows + contribution_windows(record)
            items.append(
                EventExperience(
                    event_id=event.id,
                    title=event.title,
                    start_at=event.start_at,
                    timezone_name=event.timezone_name,
                    event_status=event.status,
                    contribution_status=record.status
                    if record
                    else ("VERIFIED" if credited_windows else None),
                    event_creator=event.created_by_user_id == user_id,
                    verified_hours=duration(merge_windows(credited_windows))
                    if credited_windows
                    else None,
                )
            )
    pages = (total + pagination.page_size - 1) // pagination.page_size
    return items, PaginationMeta(
        page=pagination.page,
        page_size=pagination.page_size,
        total_items=total,
        total_pages=pages,
        has_next=pagination.page < pages,
        has_previous=pagination.page > 1,
    )
