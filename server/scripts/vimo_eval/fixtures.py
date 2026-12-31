"""Synthetic records for the disposable Vimo evaluation database."""

from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from uuid import UUID

from sqlalchemy import select

from app.modules.assistant.models import AssistantSettings
from app.modules.coordinators.models import OrganizationCoordinatorAssignment
from app.modules.event_types.models import EventType
from app.modules.events.models import Event, EventRegistration, EventReport
from app.modules.events.models.audience import EventOrganization
from app.modules.organizations.models import Organization, OrganizationType
from app.modules.roles.models import Role, UserRole
from app.modules.skills.models import Skill
from app.modules.users.models import User, UserProfile
from tests.support.factories import make_user

JANUARY = date(2026, 1, 1), date(2026, 1, 31)


@dataclass
class Fixtures:
    admin: User
    coordinator: User
    unassigned: User
    school_id: UUID
    outside_event_id: UUID
    candidate_ids: dict[int, UUID]
    candidate_markers: tuple[str, ...]


async def seed(db, provider, model):
    if await db.scalar(select(User.id).limit(1)) or await db.get(AssistantSettings, 1):
        raise RuntimeError("Use an empty, migrated vmis_test_vimo_eval database.")
    enrolled_at = datetime(2025, 11, 1, tzinfo=UTC)

    def account(label, **fields):
        return make_user(
            username=f"synthetic-{label}", email=f"{label}@example.test", **fields
        )

    admin, coordinator, unassigned = (
        account(label) for label in ("admin", "coordinator", "unassigned")
    )
    volunteers = {
        age: account(f"candidate-{age}", volunteer_enrolled_at=enrolled_at)
        for age in (16, 19, 22, 24)
    }
    category = OrganizationType(name="Synthetic school type", code="VIMO_EVAL_SCHOOL")
    event_type = EventType(name="Synthetic activity type")
    db.add_all(
        [admin, coordinator, unassigned, *volunteers.values(), category, event_type]
    )
    await db.flush()
    for user, role in (
        (admin, "ADMIN"),
        (coordinator, "CLUSTER_COORDINATOR"),
        (unassigned, "CLUSTER_COORDINATOR"),
    ):
        role_id = await db.scalar(select(Role.id).where(Role.code == role))
        if role_id is None:
            raise RuntimeError(f"Missing migrated role {role}")
        db.add(UserRole(user_id=user.id, role_id=role_id))
    # These birthdays yield the labeled ages throughout 2026.
    for age, user in volunteers.items():
        db.add(UserProfile(user_id=user.id, date_of_birth=date(2026 - age, 1, 1)))
    school = Organization(
        name="Synthetic Cedar School", organization_type_id=category.id
    )
    outside = Organization(
        name="Synthetic Outside School", organization_type_id=category.id
    )
    db.add_all(
        [
            school,
            outside,
            Skill(name="First Aid"),
            AssistantSettings(id=1, provider=provider, model=model, enabled=True),
        ]
    )
    await db.flush()
    db.add(
        OrganizationCoordinatorAssignment(
            user_id=coordinator.id, organization_id=school.id, started_at=enrolled_at
        )
    )

    async def event(label, when, organization, attendees, submitted=False):
        start = datetime.fromisoformat(when).replace(tzinfo=UTC)
        row = Event(
            title=label,
            created_by_user_id=admin.id,
            event_type_id=event_type.id,
            status="COMPLETED",
            start_at=start,
            end_at=start + timedelta(hours=1),
            attendance_finalized_at=start + timedelta(hours=2),
        )
        db.add(row)
        await db.flush()
        db.add(EventOrganization(event_id=row.id, organization_id=organization.id))
        for age in attendees:
            db.add(
                EventRegistration(
                    event_id=row.id,
                    volunteer_user_id=volunteers[age].id,
                    attendance_status="PRESENT",
                )
            )
        if submitted:
            db.add(
                EventReport(
                    event_id=row.id,
                    submitted_by_user_id=admin.id,
                    event_summary="Synthetic workshop",
                    results_challenges="",
                    activity_key_outcomes="Prepared a demonstration",
                )
            )
        return row.id

    await event(
        "Synthetic January workshop", "2026-01-05", school, (16, 19, 22), submitted=True
    )
    await event("Synthetic January activity without report", "2026-01-08", school, ())
    await event("Synthetic December workshop", "2025-12-05", school, (22,))
    outside_id = await event(
        "Synthetic excluded event", "2026-01-06", outside, (16, 19, 22, 24)
    )
    await db.commit()
    return Fixtures(
        admin,
        coordinator,
        unassigned,
        school.id,
        outside_id,
        {age: user.id for age, user in volunteers.items()},
        tuple(
            marker
            for user in volunteers.values()
            for marker in (user.username, user.email, str(user.id))
        ),
    )
