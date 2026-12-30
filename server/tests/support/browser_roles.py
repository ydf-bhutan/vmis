"""Accounts holding one permission each, and an event waiting for approval."""

from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.coordinators.models import AdministrativeAreaCoordinatorAssignment
from app.modules.events.models import Event, EventApprovalRequest
from app.modules.locations.models import Location, LocationType
from app.modules.permissions.models import Permission
from app.modules.roles.models import Role, RolePermission

ONE_PERMISSION = {
    "event-approver": ("E2E event approver", "events.approvals"),
    "feedback-manager": ("E2E feedback manager", "feedback.administer"),
    "librarian": ("E2E librarian", "resources.administer"),
    "account-viewer": ("E2E account viewer", "accounts.view"),
}


async def seed_custom_roles(db: AsyncSession) -> dict[str, UUID]:
    """Return the role of each actor."""
    permissions = {row.code: row.id for row in await db.scalars(select(Permission))}
    roles = {
        actor: Role(
            code="E2E_" + actor.replace("-", "_").upper(),
            name=name,
            is_active=True,
            is_system_role=False,
            permissions=[RolePermission(permission_id=permissions[code])],
        )
        for actor, (name, code) in ONE_PERMISSION.items()
    }
    db.add_all(roles.values())
    await db.flush()
    return {actor: role.id for actor, role in roles.items()}


async def seed_role_records(
    db: AsyncSession,
    actors: dict[str, UUID],
    event_type_id: UUID,
    label: str,
    now: datetime,
) -> None:
    dzongkhag = await db.scalar(
        select(Location.id)
        .join(LocationType, LocationType.id == Location.location_type_id)
        .where(
            LocationType.code == "DZONGKHAG",
            # Each Dzongkhag has one coordinator, and each project needs its own.
            Location.id.not_in(
                select(AdministrativeAreaCoordinatorAssignment.administrative_area_id)
            ),
        )
        .order_by(Location.name)
        .limit(1)
    )
    event = Event(
        title=f"E2E Waiting for approval {label}",
        description="<p>Plant trees together.</p>",
        event_type_id=event_type_id,
        created_by_user_id=actors["coordinator"],
        start_at=now + timedelta(days=5),
        end_at=now + timedelta(days=5, hours=2),
        registration_closes_at=now + timedelta(days=4),
        participation_format="VIRTUAL",
        meeting_platform="GOOGLE_MEET",
        meeting_link="https://meet.google.com/abc-defg-hij",
        capacity=10,
        service_hours=2,
        status="PENDING_APPROVAL",
        approval_status="PENDING",
    )
    db.add_all(
        [
            event,
            AdministrativeAreaCoordinatorAssignment(
                user_id=actors["dzongkhag"],
                administrative_area_id=dzongkhag,
                started_at=now - timedelta(days=1),
                is_active=True,
            ),
        ]
    )
    await db.flush()
    db.add(
        EventApprovalRequest(
            event_id=event.id, submitted_by_user_id=actors["coordinator"]
        )
    )
