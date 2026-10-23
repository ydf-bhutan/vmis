import uuid
from datetime import date

import pytest_asyncio
from sqlalchemy import select

from app.modules.permissions.models import Permission
from app.modules.resource_categories.models import ResourceCategory
from app.modules.roles.models import Role, RolePermission
from app.seeders.resource_permissions import RESOURCE_PERMISSIONS
from tests.support import onboarding as flows

pytestmark = flows.pytestmark


@pytest_asyncio.fixture
async def resources(workflow):
    db = workflow["db"]
    role = await db.scalar(select(Role).where(Role.code == "TEST_LOCATION_MANAGER"))
    for code in RESOURCE_PERMISSIONS:
        permission = await db.scalar(select(Permission).where(Permission.code == code))
        db.add(RolePermission(role_id=role.id, permission_id=permission.id))
    category = ResourceCategory(
        name=f"Resource guidance {uuid.uuid4()}",
        description="Test category",
        is_active=True,
    )
    db.add(category)
    await db.commit()
    workflow["resource_category_id"] = str(category.id)
    return workflow


def payload(w, **changes):
    return {
        "name": "Volunteer handbook",
        "resource_category_id": w["resource_category_id"],
        "resource_date": date(2026, 10, 11).isoformat(),
        "description": "<p><strong>Guidance</strong></p>",
        "access_all": True,
        "role_ids": [],
        "action": "DRAFT",
        "attachment_file_ids": [],
        **changes,
    }


async def test_create_edit_publish_archive_and_restore(resources):
    w = resources
    row = await flows.call(w, "POST", "/resources", payload(w), expected=201)
    assert row["status"] == "DRAFT"
    path = "/resources/" + row["id"]
    update = {
        key: value
        for key, value in payload(w, name="Edited handbook", action=None).items()
        if key not in {"action", "attachment_file_ids"}
    }
    update["status"] = "ACTIVE"
    active = await flows.call(w, "PATCH", path, update)
    assert active["status"] == "ACTIVE" and active["name"] == "Edited handbook"
    assert (
        len(await flows.call(w, "GET", "/resources?search=Edited&status=ACTIVE")) == 1
    )
    assert (await flows.call(w, "GET", path, as_user="volunteer"))["id"] == row["id"]
    assert (await flows.call(w, "POST", path + "/archive"))["status"] == "ARCHIVED"
    await flows.call(w, "GET", path, as_user="volunteer", expected=404)
    assert (await flows.call(w, "POST", path + "/restore"))["status"] == "ACTIVE"
    await flows.call(w, "DELETE", path, expected=405)


async def test_role_access_and_management_permissions(resources):
    w = resources
    volunteer = await w["db"].scalar(select(Role).where(Role.code == "VOLUNTEER"))
    row = await flows.call(
        w,
        "POST",
        "/resources",
        payload(
            w,
            action="ACTIVE",
            access_all=False,
            role_ids=[str(volunteer.id)],
        ),
        expected=201,
    )
    path = "/resources/" + row["id"]
    assert (await flows.call(w, "GET", path, as_user="volunteer"))["id"] == row["id"]
    await flows.call(w, "GET", path, as_user="applicant", expected=404)
    await flows.call(
        w, "POST", "/resources", payload(w), as_user="volunteer", expected=403
    )
    await flows.call(w, "POST", path + "/archive", as_user="volunteer", expected=403)


async def test_draft_restore_and_private_attachment(resources):
    w = resources
    file_id = await flows.ready_document(
        w, as_user="admin", purpose="RESOURCE_ATTACHMENT"
    )
    row = await flows.call(
        w,
        "POST",
        "/resources",
        payload(w, attachment_file_ids=[file_id]),
        expected=201,
    )
    path = "/resources/" + row["id"]
    archived = await flows.call(w, "POST", path + "/archive")
    assert archived["status"] == "ARCHIVED"
    restored = await flows.call(w, "POST", path + "/restore")
    assert restored["status"] == "DRAFT"
    await flows.call(w, "GET", path, as_user="volunteer", expected=404)
    attachment = restored["attachments"][0]
    download = await flows.call(w, "GET", f"{path}/attachments/{attachment['id']}")
    assert download["download_url"]


async def test_invalid_category_and_contradictory_admin_access(resources):
    w = resources
    await flows.call(
        w,
        "POST",
        "/resources",
        payload(w, resource_category_id=str(uuid.uuid4())),
        expected=422,
    )
    admin = await w["db"].scalar(select(Role).where(Role.code == "ADMIN"))
    volunteer = await w["db"].scalar(select(Role).where(Role.code == "VOLUNTEER"))
    await flows.call(
        w,
        "POST",
        "/resources",
        payload(
            w,
            access_all=False,
            role_ids=[str(admin.id), str(volunteer.id)],
        ),
        expected=422,
    )
