import uuid
from datetime import timedelta

import pytest_asyncio
from sqlalchemy import select

from app.modules.announcements.models import Announcement
from app.modules.announcements.services.announcements import publish_due
from app.modules.audit.models import AuditOutbox
from app.modules.locations.models import Location
from app.modules.onboarding.services.common import now
from app.modules.permissions.models import Permission
from app.modules.roles.models import Role, RolePermission
from app.modules.roles.repositories.roles import assign_account_role
from app.modules.users.models import UserProfile
from tests.support import onboarding as flows

pytestmark = flows.pytestmark


@pytest_asyncio.fixture
async def announcements(workflow):
    role = await workflow["db"].scalar(
        select(Role).where(Role.code == "TEST_LOCATION_MANAGER")
    )
    for code in ("announcements.view", "announcements.manage"):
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
    assert published["edited_at"] is None
    published_update = {**update, "title": "Published announcement"}
    edited = await flows.call(w, "PATCH", path, published_update)
    assert edited["edited_at"] and edited["published_at"] == published["published_at"]
    assert (
        len(
            await flows.call(
                w, "GET", "/announcements?search=Published&status=PUBLISHED"
            )
        )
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
    rescheduled = await flows.call(
        w, "POST", path + "/schedule", {"scheduled_at": later.isoformat()}
    )
    assert rescheduled["status"] == "SCHEDULED"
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
    changed = await flows.call(w, "PATCH", path, update)
    assert (
        changed["scheduled_at"] == rescheduled["scheduled_at"]
        and changed["edited_at"] is None
    )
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


async def test_location_target_matches_profile_ancestor(announcements):
    w = announcements
    dzongkhag_id = uuid.UUID(w["area"])
    child = await w["db"].scalar(
        select(Location).where(Location.parent_id == dzongkhag_id).limit(1)
    )
    assert child is not None
    profile = await w["db"].get(UserProfile, w["users"]["volunteer"])
    profile.location_id = child.id
    profile.country_id = child.country_id
    await w["db"].commit()

    row = await flows.call(
        w,
        "POST",
        "/announcements",
        payload(action="PUBLISH_NOW", target_all=False, location_ids=[w["area"]]),
        expected=201,
    )
    path = "/announcements/" + row["id"]
    assert (await flows.call(w, "GET", path, as_user="volunteer"))["id"] == row["id"]
    await flows.call(w, "GET", path, as_user="applicant", expected=404)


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


async def test_published_announcement_requires_a_description(announcements):
    for content in ("", "<p> </p>", "<p>&nbsp;</p><br>"):
        refused = await flows.call(
            announcements,
            "POST",
            "/announcements",
            payload(content=content, action="PUBLISH_NOW"),
            expected=422,
        )
        assert refused["detail"] == "Add a description before publishing"


def update_payload(**changes):
    return {
        key: value
        for key, value in payload(**changes).items()
        if key not in {"action", "attachment_file_ids"}
    }


async def test_published_edit_marker_stale_edits_and_safe_audit(announcements):
    w = announcements
    row = await flows.call(
        w, "POST", "/announcements", payload(action="PUBLISH_NOW"), expected=201
    )
    path = "/announcements/" + row["id"]
    assert row["edited_at"] is None
    changed = await flows.call(
        w,
        "PATCH",
        path,
        update_payload(
            title="Corrected notice",
            content="<script>alert(1)</script><p>Correction</p>",
            expected_updated_at=row["updated_at"],
        ),
    )
    assert changed["content"] == "<p>Correction</p>"
    assert changed["edited_at"] and changed["published_at"] == row["published_at"]
    assert changed["updated_at"] != row["updated_at"]
    reader = await flows.call(w, "GET", path, as_user="volunteer")
    assert reader["edited_at"] == changed["edited_at"]
    feed = await flows.call(w, "GET", "/announcements", as_user="volunteer")
    assert feed[0]["edited_at"] == changed["edited_at"]
    await flows.call(
        w,
        "PATCH",
        path,
        update_payload(title="Stale correction", expected_updated_at=row["updated_at"]),
        expected=409,
    )
    unchanged = await flows.call(
        w,
        "PATCH",
        path,
        update_payload(
            title="Corrected notice",
            content=changed["content"],
            expected_updated_at=changed["updated_at"],
        ),
    )
    assert unchanged["edited_at"] == changed["edited_at"]
    audits = (
        await w["db"].scalars(
            select(AuditOutbox.payload).where(
                AuditOutbox.payload["entity_id"].astext == row["id"],
                AuditOutbox.payload["action"].astext == "announcement_updated",
            )
        )
    ).all()
    assert [audit["changes"] for audit in audits] == [{"fields": ["title", "content"]}]
    await flows.call(w, "POST", path + "/archive")
    await flows.call(w, "PATCH", path, update_payload(), expected=409)


async def test_delete_retains_record_and_hides_all_access_paths(announcements):
    w = announcements
    file_id = await flows.ready_document(
        w, as_user="admin", purpose="ANNOUNCEMENT_ATTACHMENT"
    )
    row = await flows.call(
        w,
        "POST",
        "/announcements",
        payload(action="PUBLISH_NOW", attachment_file_ids=[file_id]),
        expected=201,
    )
    path = "/announcements/" + row["id"]
    response = await w["client"].delete("/api/v1" + path, headers=w["headers"]["admin"])
    assert response.status_code == 204 and not response.content
    assert response.headers["cache-control"] == "no-store"
    for user in ["admin", "volunteer"]:
        assert await flows.call(w, "GET", "/announcements", as_user=user) == []
        await flows.call(w, "GET", path, as_user=user, expected=404)
        await flows.call(
            w,
            "GET",
            path + "/attachments/" + row["attachments"][0]["id"],
            as_user=user,
            expected=404,
        )
    await flows.call(w, "PATCH", path, update_payload(), expected=404)
    await flows.call(w, "POST", path + "/publish", expected=404)
    again = await w["client"].delete("/api/v1" + path, headers=w["headers"]["admin"])
    assert again.status_code == 404
    model = await w["db"].get(Announcement, uuid.UUID(row["id"]))
    await w["db"].refresh(model)
    assert model.deleted_at and model.deleted_by_user_id == w["users"]["admin"]
    assert model.content == row["content"]
    audits = (
        await w["db"].scalars(
            select(AuditOutbox.payload).where(
                AuditOutbox.payload["entity_id"].astext == str(model.id),
                AuditOutbox.payload["action"].astext == "announcement_deleted",
            )
        )
    ).all()
    assert [audit["actor_user_id"] for audit in audits] == [str(w["users"]["admin"])]


async def test_deleted_schedule_is_never_published(announcements):
    w = announcements
    row = await flows.call(
        w,
        "POST",
        "/announcements",
        payload(
            action="SCHEDULE", scheduled_at=(now() + timedelta(hours=1)).isoformat()
        ),
        expected=201,
    )
    response = await w["client"].delete(
        "/api/v1/announcements/" + row["id"], headers=w["headers"]["admin"]
    )
    assert response.status_code == 204
    model = await w["db"].get(Announcement, uuid.UUID(row["id"]))
    model.scheduled_at = now() - timedelta(seconds=1)
    await w["db"].commit()
    assert await publish_due(w["db"]) == 0
    await w["db"].refresh(model)
    assert model.published_at is None


async def test_announcement_writes_require_correct_permissions(announcements):
    w = announcements
    row = await flows.call(
        w, "POST", "/announcements", payload(action="PUBLISH_NOW"), expected=201
    )
    path = "/announcements/" + row["id"]
    for user, expected in [("volunteer", 403), ("anonymous", 401)]:
        response = await w["client"].delete(
            "/api/v1" + path, headers=w["headers"].get(user, {})
        )
        assert response.status_code == expected
        await flows.call(
            w, "PATCH", path, update_payload(), as_user=user, expected=expected
        )
    db = w["db"]
    reviewer = Role(code="TEST_ANNOUNCEMENT_REVIEWER", name="Announcement reviewer")
    db.add(reviewer)
    await db.flush()
    await assign_account_role(db, w["users"]["volunteer"], reviewer)
    for code, expected in (("announcements.view", 403), ("announcements.manage", 200)):
        permission = await db.scalar(select(Permission).where(Permission.code == code))
        db.add(RolePermission(role_id=reviewer.id, permission_id=permission.id))
        await db.commit()
        await flows.call(
            w, "PATCH", path, update_payload(), as_user="volunteer", expected=expected
        )
