import uuid
from datetime import timedelta

import pytest_asyncio
from sqlalchemy import select

from app.modules.announcements.models import Announcement
from app.modules.announcements.services.announcements import publish_due
from app.modules.onboarding.services.common import now
from app.modules.permissions.models import Permission
from app.modules.roles.models import Role, RolePermission
from app.seeders.announcement_permissions import ANNOUNCEMENT_PERMISSIONS
from tests.support import onboarding as flows

pytestmark = flows.pytestmark


@pytest_asyncio.fixture
async def announcements(workflow):
    role = await workflow["db"].scalar(
        select(Role).where(Role.code == "TEST_LOCATION_MANAGER")
    )
    for code in ANNOUNCEMENT_PERMISSIONS:
        permission = await workflow["db"].scalar(
            select(Permission).where(Permission.code == code)
        )
        workflow["db"].add(RolePermission(role_id=role.id, permission_id=permission.id))
    await workflow["db"].commit()
    return workflow


def payload(**changes):
    return {
        "title": "Volunteer registration opens",
        "content": "<p><strong>Register</strong> this week.</p>",
        "target_all": True,
        "role_ids": [],
        "location_ids": [],
        "organization_ids": [],
        "attachment_file_ids": [],
        "action": "DRAFT",
        **changes,
    }


async def test_draft_edit_and_publish(announcements):
    w = announcements
    row = await flows.call(w, "POST", "/announcements", payload(), expected=201)
    assert row["status"] == "DRAFT" and row["published_at"] is None
    path = "/announcements/" + row["id"]
    changed = await flows.call(
        w,
        "PATCH",
        path,
        {
            **payload(title="Edited announcement"),
            "action": None,
            "attachment_file_ids": None,
        },
        expected=422,
    )
    assert "detail" in changed
    update = {
        key: value
        for key, value in payload(title="Edited announcement").items()
        if key
        in {
            "title",
            "content",
            "target_all",
            "role_ids",
            "location_ids",
            "organization_ids",
        }
    }
    assert (await flows.call(w, "PATCH", path, update))[
        "title"
    ] == "Edited announcement"
    published = await flows.call(w, "POST", path + "/publish")
    assert published["status"] == "PUBLISHED" and published["published_at"]
    published_update = {**update, "title": "Published announcement"}
    await flows.call(w, "PATCH", path, published_update, expected=409)
    assert (
        len(await flows.call(w, "GET", "/announcements?search=Edited&status=PUBLISHED"))
        == 1
    )
    assert len(await flows.call(w, "GET", "/announcements", as_user="volunteer")) == 1


async def test_schedule_reschedule_cancel_and_automatic_publication(announcements):
    w = announcements
    future = now() + timedelta(days=1)
    row = await flows.call(
        w,
        "POST",
        "/announcements",
        payload(action="SCHEDULE", scheduled_at=future.isoformat()),
        expected=201,
    )
    path = "/announcements/" + row["id"]
    later = future + timedelta(days=1)
    assert (
        await flows.call(
            w, "POST", path + "/schedule", {"scheduled_at": later.isoformat()}
        )
    )["status"] == "SCHEDULED"
    update = {
        key: value
        for key, value in payload(title="Scheduled edit").items()
        if key
        in {
            "title",
            "content",
            "target_all",
            "role_ids",
            "location_ids",
            "organization_ids",
        }
    }
    await flows.call(w, "PATCH", path, update, expected=409)
    assert (await flows.call(w, "POST", path + "/cancel-schedule"))["status"] == "DRAFT"
    await flows.call(
        w, "POST", path + "/schedule", {"scheduled_at": future.isoformat()}
    )
    model = await w["db"].get(Announcement, uuid.UUID(row["id"]))
    model.scheduled_at = now() - timedelta(seconds=1)
    await w["db"].commit()
    assert await publish_due(w["db"]) == 1
    assert await publish_due(w["db"]) == 0
    await w["db"].refresh(model)
    assert model.status == "PUBLISHED" and model.published_at


async def test_role_targeting_and_management_authorization(announcements):
    w = announcements
    volunteer_role = await w["db"].scalar(select(Role).where(Role.code == "VOLUNTEER"))
    row = await flows.call(
        w,
        "POST",
        "/announcements",
        payload(
            action="PUBLISH_NOW", target_all=False, role_ids=[str(volunteer_role.id)]
        ),
        expected=201,
    )
    assert len(await flows.call(w, "GET", "/announcements", as_user="volunteer")) == 1
    await flows.call(
        w, "GET", "/announcements/" + row["id"], as_user="applicant", expected=404
    )
    await flows.call(
        w, "POST", "/announcements", payload(), as_user="volunteer", expected=403
    )
    await flows.call(
        w,
        "POST",
        "/announcements/" + row["id"] + "/archive",
        as_user="volunteer",
        expected=403,
    )


async def test_publish_validation_and_invalid_transitions(announcements):
    w = announcements
    empty = await flows.call(
        w,
        "POST",
        "/announcements",
        payload(title="", content=""),
        expected=422,
    )
    assert "detail" in empty
    title_draft = await flows.call(
        w,
        "POST",
        "/announcements",
        payload(content=""),
        expected=201,
    )
    invalid_title_draft = await flows.call(
        w,
        "POST",
        "/announcements",
        payload(title="", content="Partial content"),
        expected=201,
    )
    invalid_path = "/announcements/" + invalid_title_draft["id"]
    path = "/announcements/" + title_draft["id"]
    await flows.call(w, "POST", invalid_path + "/publish", expected=422)
    await flows.call(
        w,
        "POST",
        path + "/schedule",
        {"scheduled_at": (now() - timedelta(minutes=1)).isoformat()},
        expected=422,
    )
    await flows.call(w, "POST", path + "/cancel-schedule", expected=409)
    await flows.call(w, "POST", path + "/archive", expected=409)


async def test_published_announcement_allows_empty_description(announcements):
    row = await flows.call(
        announcements,
        "POST",
        "/announcements",
        payload(content="", action="PUBLISH_NOW"),
        expected=201,
    )
    assert row["status"] == "PUBLISHED" and row["content"] == ""
