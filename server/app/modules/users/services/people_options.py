"""One people list for every page, limited by the page that asks for it.

Each purpose names the permission its page needs and the people it may list. A new
page adds an entry here instead of another API. Responses never include contact
details, and search never matches email, so a name filter cannot reveal who is
registered.
"""

import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Literal

from fastapi import HTTPException
from sqlalchemy import ColumnElement, exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.models import AuditLog
from app.modules.coordinators.models import CoordinatorApplication
from app.modules.coordinators.services.scope import (
    area_scope,
    organization_scope,
    role_exists,
)
from app.modules.events.models import Event
from app.modules.events.services.event_access import event_visibility_context
from app.modules.onboarding.services.common import WorkflowActor
from app.modules.users.models import User, UserProfile, UserStatus
from app.modules.users.repositories.users import display_name
from app.shared import PaginationParams
from app.shared.responses import paginate_mappings

PeoplePurpose = Literal[
    "audit-logs",
    "coordinator-applications",
    "appoint-coordinator",
    "event-coordinators",
]


async def _audited(db, actor, event_id):
    return exists().where(AuditLog.actor_user_id == User.id)


async def _coordinator_applicants(db, actor, event_id):
    return exists().where(CoordinatorApplication.applicant_user_id == User.id)


async def _appointable(db, actor, event_id):
    return (User.status == UserStatus.ACTIVE) & ~role_exists(User.id, "ADMIN")


async def _event_coordinators(db, actor, event_id):
    """Coordinators with a live assignment, for people who run the event."""
    if event_id is None:
        raise HTTPException(422, "Choose an event")
    event = await db.get(Event, event_id)
    is_admin, _ = await event_visibility_context(db, actor.user_id)
    if event is None or not (is_admin or event.created_by_user_id == actor.user_id):
        raise HTTPException(404, "Event not found")
    return (
        (User.status == UserStatus.ACTIVE)
        & User.id.is_distinct_from(event.created_by_user_id)
        & or_(
            organization_scope(User.id).correlate(User).exists(),
            area_scope(User.id).correlate(User).exists(),
        )
    )


@dataclass(frozen=True)
class PeopleList:
    permission: str
    people: Callable[
        [AsyncSession, WorkflowActor, uuid.UUID | None], Awaitable[ColumnElement[bool]]
    ]


PEOPLE_LISTS: dict[PeoplePurpose, PeopleList] = {
    "audit-logs": PeopleList("audit_logs.read", _audited),
    "coordinator-applications": PeopleList(
        "coordinators.applications.read_all", _coordinator_applicants
    ),
    "appoint-coordinator": PeopleList("coordinators.assignments.manage", _appointable),
    "event-coordinators": PeopleList("events.coordinators", _event_coordinators),
}


async def list_people(
    db: AsyncSession,
    actor: WorkflowActor,
    purpose: PeoplePurpose,
    pagination: PaginationParams,
    *,
    search: str | None = None,
    event_id: uuid.UUID | None = None,
):
    entry = PEOPLE_LISTS[purpose]
    actor.require(entry.permission)
    name = display_name()
    statement = (
        select(
            User.id,
            name.label("name"),
            User.username,
            # Photos can be opened only by people who can view accounts.
            *(
                [UserProfile.profile_image_file_id.label("avatar_file_id")]
                if "users.read" in actor.permissions
                else []
            ),
            func.count().over(partition_by=func.lower(name)).label("same_name"),
        )
        .outerjoin(UserProfile, UserProfile.user_id == User.id)
        .where(User.deleted_at.is_(None), await entry.people(db, actor, event_id))
        .order_by(func.lower(name), User.id)
    )
    if term := (search or "").strip():
        statement = statement.where(
            or_(
                name.icontains(term, autoescape=True),
                User.username.icontains(term, autoescape=True),
                UserProfile.full_name.icontains(term, autoescape=True),
            )
        )
    rows, meta = await paginate_mappings(db, statement, pagination)
    return [
        {
            "id": row["id"],
            "name": f"{row['name']} ({row['username']})"
            if row["same_name"] > 1 and row["name"] != row["username"]
            else row["name"],
            "avatar_file_id": row.get("avatar_file_id"),
        }
        for row in rows
    ], meta
