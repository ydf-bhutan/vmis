import uuid
from datetime import date

import pytest_asyncio
from sqlalchemy import select

from app.modules.audit.models import AuditOutbox
from app.modules.resource_categories.models import ResourceCategory
from app.modules.roles.models import Role
from tests.support import onboarding as flows

pytestmark = flows.pytestmark


@pytest_asyncio.fixture
async def resources(workflow):
    db = workflow["db"]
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


async def test_public_resources_are_explicit_active_and_have_safe_projection(resources):
    w = resources
    private = await flows.call(
        w, "POST", "/resources", payload(w, action="ACTIVE"), expected=201
    )
    assert private["is_public"] is False
    draft = await flows.call(
        w, "POST", "/resources", payload(w, is_public=True), expected=201
    )
    public = await flows.call(
        w,
        "POST",
        "/resources",
        payload(w, action="ACTIVE", is_public=True),
        expected=201,
    )
    response = await w["client"].get(
        "/api/v1/public/resources?page_size=1&status=DRAFT"
    )
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert response.json()["meta"]["total_items"] == 1
    assert [item["id"] for item in response.json()["data"]] == [public["id"]]
    assert set(response.json()["data"][0]) == {
        "id",
        "name",
        "category",
        "resource_date",
        "attachment_count",
        "youtube_video_id",
        "learning_platform_url",
    }
    for row in [private, draft]:
        await flows.call(
            w,
            "GET",
            "/public/resources/" + row["id"],
            as_user="anonymous",
            expected=404,
        )
    detail = await flows.call(
        w, "GET", "/public/resources/" + public["id"], as_user="anonymous"
    )
    assert detail["description"] and detail["attachments"] == []
    assert not {
        "roles",
        "access_all",
        "is_public",
        "created_by_user_id",
        "status",
    }.intersection(detail)
    await flows.call(w, "POST", "/resources/" + public["id"] + "/archive")
    await flows.call(
        w, "GET", "/public/resources/" + public["id"], as_user="anonymous", expected=404
    )
    assert await flows.call(w, "GET", "/public/resources", as_user="anonymous") == []


async def test_learning_platform_filter_respects_publication_and_updates(resources):
    w = resources
    platform = await flows.call(
        w,
        "POST",
        "/resources",
        payload(
            w,
            action="ACTIVE",
            is_public=True,
            learning_platform_url="https://example.com/course",
        ),
        expected=201,
    )
    private = await flows.call(
        w,
        "POST",
        "/resources",
        payload(
            w, action="ACTIVE", learning_platform_url="https://example.com/private"
        ),
        expected=201,
    )
    rows = await flows.call(
        w, "GET", "/public/resources?material_type=PLATFORMS", as_user="anonymous"
    )
    assert [item["id"] for item in rows] == [platform["id"]]
    assert rows[0]["learning_platform_url"] == "https://example.com/course"
    await flows.call(
        w,
        "GET",
        "/public/resources/" + private["id"],
        as_user="anonymous",
        expected=404,
    )
    detail = await flows.call(
        w, "GET", "/public/resources/" + platform["id"], as_user="anonymous"
    )
    assert detail["learning_platform_url"] == "https://example.com/course"
    update = payload(w, is_public=True)
    update.pop("action")
    update["name"] = "Updated platform"
    updated = await flows.call(w, "PATCH", "/resources/" + platform["id"], update)
    assert updated["learning_platform_url"] == "https://example.com/course"


async def test_public_filters_and_categories_do_not_disclose_private_records(resources):
    w = resources
    hidden_category = ResourceCategory(name="Private category", is_active=True)
    w["db"].add(hidden_category)
    await w["db"].commit()
    await flows.call(
        w,
        "POST",
        "/resources",
        payload(w, action="ACTIVE", resource_category_id=str(hidden_category.id)),
        expected=201,
    )
    for name in ["Alpha", "Beta"]:
        await flows.call(
            w,
            "POST",
            "/resources",
            payload(
                w,
                name=name,
                action="ACTIVE",
                is_public=True,
                youtube_url="https://youtu.be/dQw4w9WgXcQ",
            ),
            expected=201,
        )
    response = await w["client"].get(
        "/api/v1/public/resources?page_size=1&page=2&sort_by=name&sort_order=asc&material_type=VIDEOS"
    )
    assert response.status_code == 200
    assert response.json()["meta"]["total_items"] == 2
    assert [row["name"] for row in response.json()["data"]] == ["Beta"]
    assert (
        await flows.call(
            w, "GET", "/public/resources?material_type=DOCUMENTS", as_user="anonymous"
        )
        == []
    )
    assert (
        await flows.call(
            w, "GET", "/public/resources?search=Private", as_user="anonymous"
        )
        == []
    )
    assert (
        await flows.call(
            w,
            "GET",
            "/public/resources?category_id=" + str(hidden_category.id),
            as_user="anonymous",
        )
        == []
    )
    categories = await flows.call(
        w, "GET", "/public/resources/categories", as_user="anonymous"
    )
    assert [row["id"] for row in categories] == [w["resource_category_id"]]
    for query in ["page_size=101", "page=0", "sort_by=unknown", "search=" + "a" * 201]:
        await flows.call(
            w, "GET", "/public/resources?" + query, as_user="anonymous", expected=422
        )


async def test_public_download_checks_exact_attachment_and_current_visibility(
    resources,
):
    w = resources
    document = await flows.ready_document(
        w, as_user="admin", purpose="RESOURCE_ATTACHMENT"
    )
    row = await flows.call(
        w,
        "POST",
        "/resources",
        payload(w, action="ACTIVE", is_public=True, attachment_file_ids=[document]),
        expected=201,
    )
    path = "/public/resources/" + row["id"]
    detail = await flows.call(w, "GET", path, as_user="anonymous")
    attachment = detail["attachments"][0]
    assert set(attachment) == {"id", "file_name", "file_size", "mime_type"}
    download = await flows.call(
        w, "GET", path + "/attachments/" + attachment["id"], as_user="anonymous"
    )
    assert set(download) == {"download_url", "expires_at"} and download["download_url"]
    preview_path = path + "/attachments/" + attachment["id"] + "/preview"
    preview = await w["client"].get("/api/v1" + preview_path)
    assert preview.status_code == 200
    assert preview.headers["Cache-Control"] == "no-store"
    assert set(preview.json()["data"]) == {"download_url", "expires_at"}
    summaries = await flows.call(w, "GET", "/public/resources", as_user="anonymous")
    assert summaries[0]["attachment_count"] == 1
    foreign_file = await flows.ready_document(
        w, as_user="admin", purpose="RESOURCE_ATTACHMENT"
    )
    foreign = await flows.call(
        w,
        "POST",
        "/resources",
        payload(w, action="ACTIVE", attachment_file_ids=[foreign_file]),
        expected=201,
    )
    foreign_attachment = foreign["attachments"][0]["id"]
    for resource_path in (path, "/public/resources/" + foreign["id"]):
        await flows.call(
            w,
            "GET",
            resource_path + "/attachments/" + foreign_attachment + "/preview",
            as_user="anonymous",
            expected=404,
        )
    await flows.call(
        w,
        "GET",
        path + "/attachments/" + foreign_attachment,
        as_user="anonymous",
        expected=404,
    )
    await flows.call(
        w,
        "GET",
        "/public/resources/" + foreign["id"] + "/attachments/" + foreign_attachment,
        as_user="anonymous",
        expected=404,
    )
    await flows.call(
        w,
        "GET",
        path + "/attachments/" + str(uuid.uuid4()),
        as_user="anonymous",
        expected=404,
    )
    # Omitted visibility preserves it (e.g. an older editor toggling status).
    update = {
        key: value for key, value in payload(w, action=None).items() if key != "action"
    }
    preserved = await flows.call(w, "PATCH", "/resources/" + row["id"], update)
    assert preserved["is_public"] is True
    await flows.call(
        w, "PATCH", "/resources/" + row["id"], {**update, "is_public": False}
    )
    await flows.call(w, "GET", path, as_user="anonymous", expected=404)
    await flows.call(w, "GET", preview_path, as_user="anonymous", expected=404)
    await flows.call(
        w,
        "GET",
        path + "/attachments/" + attachment["id"],
        as_user="anonymous",
        expected=404,
    )


async def test_public_cannot_target_roles_or_bypass_management_permissions(resources):
    w = resources
    volunteer = await w["db"].scalar(select(Role).where(Role.code == "VOLUNTEER"))
    restricted = {"access_all": False, "role_ids": [str(volunteer.id)]}
    await flows.call(
        w, "POST", "/resources", payload(w, is_public=True, **restricted), expected=422
    )
    row = await flows.call(
        w,
        "POST",
        "/resources",
        payload(w, action="ACTIVE", is_public=True),
        expected=201,
    )
    update = {
        key: value for key, value in payload(w, **restricted).items() if key != "action"
    }
    await flows.call(w, "PATCH", "/resources/" + row["id"], update, expected=422)
    await flows.call(
        w, "PATCH", "/resources/" + row["id"], {**update, "is_public": False}
    )
    await flows.call(
        w, "GET", "/public/resources/" + row["id"], as_user="anonymous", expected=404
    )
    await flows.call(
        w,
        "POST",
        "/resources",
        payload(w, is_public=True),
        as_user="anonymous",
        expected=401,
    )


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


async def test_delete_requires_permission_and_removes_public_and_private_access(
    resources,
):
    w = resources
    file_id = await flows.ready_document(
        w, as_user="admin", purpose="RESOURCE_ATTACHMENT"
    )
    row = await flows.call(
        w,
        "POST",
        "/resources",
        payload(w, action="ACTIVE", is_public=True, attachment_file_ids=[file_id]),
        expected=201,
    )
    path = "/resources/" + row["id"]
    attachment = row["attachments"][0]["id"]
    await flows.call(w, "DELETE", path, as_user="volunteer", expected=403)
    response = await w["client"].delete("/api/v1" + path, headers=w["headers"]["admin"])
    assert response.status_code == 204
    await flows.call(w, "GET", path, expected=404)
    await flows.call(w, "GET", f"{path}/attachments/{attachment}", expected=404)
    public = await w["client"].get(f"/api/v1/public/resources/{row['id']}")
    assert public.status_code == 404
    public_download = await w["client"].get(
        f"/api/v1/public/resources/{row['id']}/attachments/{attachment}"
    )
    assert public_download.status_code == 404
    assert not await flows.call(w, "GET", "/resources?search=Volunteer%20handbook")
    assert await w["db"].scalar(
        select(AuditOutbox).where(
            AuditOutbox.payload["action"].astext == "resource_deleted",
            AuditOutbox.payload["entity_id"].astext == row["id"],
        )
    )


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
