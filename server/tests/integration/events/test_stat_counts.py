"""Number cards: every count equals the list that its card opens."""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.modules.coordinators.models import (
    AdministrativeAreaCoordinatorAssignment,
    OrganizationCoordinatorAssignment,
)
from app.modules.events.models import (
    Event,
    EventApprovalRequest,
    EventRegistration,
    EventSession,
    EventSessionAttendance,
)
from app.modules.permissions.models import Permission
from app.modules.roles.models import Role, RolePermission
from app.modules.roles.repositories.roles import assign_account_role
from tests.integration.events.test_draft_visibility import _event, events
from tests.support import onboarding as flows

pytestmark = flows.pytestmark
__all__ = ["events"]


async def _count(w, path, user):
    return len(await flows.call(w, "GET", path, as_user=user))


async def test_event_counts_equal_the_filtered_list(events):
    w = events
    db = w["db"]
    for person, code in {
        "other_volunteer": "CLUSTER_COORDINATOR",
        "other_applicant": "DZONGKHAG_COORDINATOR",
    }.items():
        role = await db.scalar(select(Role).where(Role.code == code))
        await assign_account_role(db, w["users"][person], role)
    # A reviewer who is not an administrator sees more than their own events.
    reviewer = await db.scalar(select(Role).where(Role.code == "DZONGKHAG_COORDINATOR"))
    approvals = await db.scalar(
        select(Permission.id).where(Permission.code == "events.approvals")
    )
    await db.execute(
        insert(RolePermission)
        .values(role_id=reviewer.id, permission_id=approvals)
        .on_conflict_do_nothing()
    )
    db.add_all(
        [
            OrganizationCoordinatorAssignment(
                user_id=w["users"]["other_volunteer"],
                organization_id=uuid.UUID((await flows.organization(w))["id"]),
                started_at=datetime.now(UTC),
                assigned_by_user_id=w["users"]["admin"],
                source="ADMIN_MANUAL",
            ),
            AdministrativeAreaCoordinatorAssignment(
                user_id=w["users"]["other_applicant"],
                administrative_area_id=uuid.UUID(w["area"]),
                started_at=datetime.now(UTC),
                assigned_by_user_id=w["users"]["admin"],
                source="ADMIN_MANUAL",
            ),
        ]
    )
    now = datetime.now(UTC)
    for owner in ("admin", "applicant", "other_volunteer", "other_applicant"):
        for status in ("DRAFT", "PENDING_APPROVAL", "OPEN", "CANCELLED", "COMPLETED"):
            await _event(w, owner, status=status)
        # Still stored as open, but its end has passed.
        ended: Event = await _event(w, owner, status="OPEN", title="Ended")
        ended.start_at = now - timedelta(days=2)
        ended.registration_closes_at = now - timedelta(days=3)
        ended.end_at = now - timedelta(days=1)
        full = await _event(w, owner, status="OPEN", title="Full")
        full.capacity = 1
        db.add(
            EventRegistration(
                event_id=full.id,
                volunteer_user_id=w["users"]["volunteer"],
                status="REGISTERED",
            )
        )
    changing = await _event(w, "admin", status="OPEN", title="Change to review")
    db.add(
        EventApprovalRequest(
            event_id=changing.id,
            submitted_by_user_id=w["users"]["admin"],
            request_type="CHANGE",
            status="PENDING",
        )
    )
    await db.commit()

    reviewed = await flows.call(w, "GET", "/events/summary", as_user="other_applicant")
    assert (reviewed["awaiting_approval"], reviewed["open"]) == (4, 2)
    for user in ("admin", "applicant", "other_volunteer", "other_applicant"):
        for scope in ("all", "mine"):
            summary = await flows.call(
                w, "GET", f"/events/summary?scope={scope}", as_user=user
            )
            for key, status in {
                "awaiting_approval": "PENDING_APPROVAL",
                "open": "OPEN",
                "full": "FULL",
                "completed": "COMPLETED",
                "cancelled": "CANCELLED",
            }.items():
                listed = await _count(
                    w, f"/events?page_size=100&scope={scope}&status={status}", user
                )
                assert summary[key] == listed, (user, scope, key)
                assert listed > 0, (user, scope, key)


async def test_day_attendance_counts_equal_the_roster(events):
    w = events
    db = w["db"]
    event = await _event(w, "admin", status="OPEN")
    day = EventSession(
        event_id=event.id,
        session_order=1,
        session_date=event.start_at.date(),
        start_at=event.start_at,
        end_at=event.end_at,
        service_hours=3,
    )
    db.add(day)
    people = ["applicant", "volunteer", "other_volunteer", "other_applicant"]
    registrations = [
        EventRegistration(
            event_id=event.id,
            volunteer_user_id=w["users"][person],
            status="REGISTERED",
        )
        for person in people
    ]
    db.add_all(registrations)
    await db.flush()
    # The last one has no attendance row yet, so it is not marked.
    for registration, (status, review) in zip(
        registrations, [("PRESENT", False), ("ABSENT", False), ("PRESENT", True)]
    ):
        db.add(
            EventSessionAttendance(
                event_session_id=day.id,
                event_id=event.id,
                registration_id=registration.id,
                attendance_status=status,
                attendance_review_required=review,
            )
        )
    await db.commit()

    base = f"/events/{event.id}/participants"
    summary = await flows.call(
        w, "GET", f"{base}/attendance-summary?session_id={day.id}"
    )
    assert summary["registered_count"] == 4
    for key, status in {
        "present_count": "PRESENT",
        "absent_count": "ABSENT",
        "not_marked_count": "NOT_MARKED",
        "review_count": "REVIEW_REQUIRED",
    }.items():
        rows = await flows.call(
            w, "GET", f"{base}?session_id={day.id}&attendance_status={status}"
        )
        assert summary[key] == len(rows) == 1, key
