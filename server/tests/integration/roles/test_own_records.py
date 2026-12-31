"""Nobody decides on their own record, whichever permissions they hold."""

import pytest
from sqlalchemy import select, update

from app.modules.coordinators.models import CoordinatorApplication
from app.modules.emails.services.reviewers import reviewers
from app.modules.events.models import EventApprovalRequest
from app.modules.onboarding.models import WorkflowEvent
from app.modules.organizations.models import OrganizationRegistrationRequest
from app.modules.roles.models import UserRole
from tests.integration.roles.test_permission_access import access  # noqa: F401
from tests.support.two_areas import DAY, NOW, build_area

pytestmark = pytest.mark.asyncio


async def refused_only_for_owner(access, owner, reviewer, method, path, body):  # noqa: F811
    """The same request works for another reviewer, so only ownership refuses it."""
    async with access.signed_in(reviewer) as request:
        response = await request(method, path, json=body)
        assert response.status_code == 200, response.text
    async with access.signed_in(owner) as request:
        response = await request(method, path, json=body)
        assert response.status_code == 403, response.text


@pytest.mark.parametrize("request_type", ["PUBLICATION", "CHANGE"])
async def test_event_approver_cannot_review_their_own_event(access, request_type):  # noqa: F811
    area = await build_area(access, "INSIDE", 0)
    codes = ("events.run", "events.approvals")
    owner, reviewer = await access.user(*codes), await access.user(*codes)
    event = area.event_pending if request_type == "PUBLICATION" else area.event_open
    event.created_by_user_id = owner.id
    row = EventApprovalRequest(
        event_id=event.id, submitted_by_user_id=owner.id, request_type=request_type
    )
    if request_type == "CHANGE":
        row.proposed_data = {"title": "Changed", "event_type_id": str(area.event_type)}
    access.session.add(row)
    await access.session.commit()
    path = f"/api/v1/events/{event.id}/"
    body = {"decision": "REJECT", "comment": "Needs another look"}
    if request_type == "CHANGE":
        path, body = path + "change-request/review", body | {"request_id": str(row.id)}
    else:
        path += "review"
    await refused_only_for_owner(access, owner, reviewer, "POST", path, body)


async def test_organization_request_needs_another_reviewer(access):  # noqa: F811
    area = await build_area(access, "INSIDE", 0)
    code = "organizations.requests_all"
    owner, reviewer = await access.user(code), await access.user(code)
    area.org_request.applicant_user_id = owner.id
    await access.session.commit()
    await refused_only_for_owner(
        access,
        owner,
        reviewer,
        "POST",
        f"/api/v1/admin/organization-registration-requests/{area.org_request.id}/reject",
        {"comment": "Not enough detail"},
    )


@pytest.mark.parametrize("action", ["attendance", "bulk", "import", "service-hours"])
async def test_participant_cannot_record_their_own_attendance_or_hours(access, action):  # noqa: F811
    area = await build_area(access, "INSIDE", 0)
    codes = ("events.run", "events.all_areas")
    owner, reviewer = area.volunteer, await access.user(*codes)
    role = select(UserRole.role_id).where(UserRole.user_id == reviewer.id)
    await access.session.execute(
        update(UserRole)
        .where(UserRole.user_id == owner.id)
        .values(role_id=role.scalar_subquery())
        .execution_options(synchronize_session=False)
    )
    await access.session.delete(area.session)
    if action != "service-hours":
        await access.session.delete(area.hours)
    await access.session.commit()
    base = f"/api/v1/events/{area.event_done.id}/participants"
    row = area.registration.id
    method, path, arguments = {
        "attendance": (
            "PATCH",
            f"{base}/{row}/attendance",
            {"json": {"action": "PRESENT"}},
        ),
        "bulk": (
            "PATCH",
            f"{base}/bulk-attendance",
            {"json": {"registration_ids": [str(row)], "action": "PRESENT"}},
        ),
        "import": (
            "POST",
            f"{base}/attendance/import",
            {
                "files": {
                    "file": (
                        "rows.csv",
                        f"Registration ID,Attendance status\n{row},PRESENT\n",
                        "text/csv",
                    )
                }
            },
        ),
        "service-hours": (
            "PATCH",
            f"{base}/{row}/service-hours",
            {"json": {"decision": "VERIFIED"}},
        ),
    }[action]
    for user, status in ((reviewer, 200), (owner, 403)):
        async with access.signed_in(user) as request:
            response = await request(method, path, **arguments)
        assert response.status_code == status, response.text


@pytest.mark.parametrize(
    ("model", "topic", "code"),
    [
        (
            OrganizationRegistrationRequest,
            "organization_request.submitted",
            "organizations.requests_all",
        ),
        (
            CoordinatorApplication,
            "coordinator_application.submitted",
            "coordinators.administer",
        ),
    ],
)
async def test_applicant_is_not_asked_to_review_their_own_request(
    access,  # noqa: F811
    model,
    topic,
    code,
):
    from app.core.config import get_settings

    area = await build_area(access, "INSIDE", 0)
    owner, reviewer = await access.user(code), await access.user(code)
    row = await access.session.scalar(
        select(model).where(model.applicant_user_id == area.applicant.id)
    )
    row.applicant_user_id = owner.id
    await access.session.commit()
    event = WorkflowEvent(
        topic=topic, payload={"entity_id": str(row.id)}, created_at=NOW + DAY
    )
    asked = {user.id for user in await reviewers(access.session, event, get_settings())}
    assert reviewer.id in asked
    assert owner.id not in asked
    assert area.cluster.id not in asked
