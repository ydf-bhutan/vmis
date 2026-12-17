import uuid
from datetime import timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.modules.announcements.models import Announcement, AnnouncementReceipt
from app.modules.onboarding.services.common import now
from app.modules.roles.models import Role
from tests.integration.announcements.test_announcements_integration import (
    announcements,  # noqa: F401 - pytest fixture
    payload,
    update_payload,
)
from tests.support import onboarding as flows

pytestmark = flows.pytestmark


async def publish(w, **changes):
    return await flows.call(
        w,
        "POST",
        "/announcements",
        payload(action="PUBLISH_NOW", **changes),
        expected=201,
    )


async def test_description_is_required_outside_drafts(announcements):  # noqa: F811
    w = announcements
    draft = await flows.call(
        w, "POST", "/announcements", payload(content="<p> </p>"), expected=201
    )
    assert draft["content"] == ""
    path = "/announcements/" + draft["id"]
    refused = await flows.call(w, "POST", path + "/publish", expected=422)
    assert refused["detail"] == "Add a description before publishing"
    await flows.call(
        w,
        "POST",
        path + "/schedule",
        {"scheduled_at": (now() + timedelta(hours=1)).isoformat()},
        expected=422,
    )

    live = await publish(w)
    live_path = "/announcements/" + live["id"]
    await flows.call(
        w, "PATCH", live_path, update_payload(content="<p></p>"), expected=422
    )
    assert (await flows.call(w, "GET", live_path))["content"] == live["content"]

    # The database holds the same rule for writes that bypass the service.
    model = await w["db"].get(Announcement, uuid.UUID(draft["id"]))
    model.status, model.published_at = "PUBLISHED", now()
    model.content = "<p>&nbsp;</p>"
    with pytest.raises(IntegrityError):
        await w["db"].commit()
    await w["db"].rollback()


async def test_readers_track_unread_announcements(announcements):  # noqa: F811
    w = announcements
    row = await publish(w, title="Monthly cleanup")
    path = "/announcements/" + row["id"]

    feed = await flows.call(w, "GET", "/announcements/feed", as_user="volunteer")
    assert feed["unread_count"] == 1
    assert feed["latest_unread"]["id"] == row["id"]
    assert feed["recent"][0]["is_unread"] is True
    listing = await flows.call(w, "GET", "/announcements", as_user="volunteer")
    assert listing[0]["is_unread"] is True
    detail = await flows.call(w, "GET", path, as_user="volunteer")
    assert detail["is_unread"] is True and detail["read_at"] is None
    assert detail["read_count"] is None

    # Opening the page leaves the announcement unread until the client records it.
    response = await w["client"].post(
        "/api/v1" + path + "/read", headers=w["headers"]["volunteer"]
    )
    assert response.status_code == 204
    detail = await flows.call(w, "GET", path, as_user="volunteer")
    assert detail["is_unread"] is False and detail["read_at"]
    first_read = detail["read_at"]
    await w["client"].post(
        "/api/v1" + path + "/read", headers=w["headers"]["volunteer"]
    )
    detail = await flows.call(w, "GET", path, as_user="volunteer")
    assert detail["read_at"] == first_read

    feed = await flows.call(w, "GET", "/announcements/feed", as_user="volunteer")
    assert feed["unread_count"] == 0 and feed["latest_unread"] is None
    assert feed["recent"][0]["is_unread"] is False
    assert (
        await flows.call(
            w, "GET", "/announcements?unread_only=true", as_user="volunteer"
        )
        == []
    )

    manager_view = await flows.call(w, "GET", path)
    assert manager_view["read_count"] == 1
    readers = await flows.call(w, "GET", path + "/readers")
    assert [item["user_id"] for item in readers] == [str(w["users"]["volunteer"])]
    assert readers[0]["name"]
    await flows.call(w, "GET", path + "/readers", as_user="volunteer", expected=403)


async def test_mark_all_and_unread_window(announcements):  # noqa: F811
    w = announcements
    first = await publish(w, title="First notice")
    await publish(w, title="Second notice")
    old = await publish(w, title="Old notice")
    model = await w["db"].get(Announcement, uuid.UUID(old["id"]))
    model.published_at = now() - timedelta(days=45)
    await w["db"].commit()

    feed = await flows.call(w, "GET", "/announcements/feed", as_user="volunteer")
    assert feed["unread_count"] == 2
    unread = await flows.call(
        w, "GET", "/announcements?unread_only=true", as_user="volunteer"
    )
    assert {item["title"] for item in unread} == {"First notice", "Second notice"}

    marked = await flows.call(w, "POST", "/announcements/read-all", as_user="volunteer")
    assert marked == {"marked": 2}
    again = await flows.call(w, "POST", "/announcements/read-all", as_user="volunteer")
    assert again == {"marked": 0}
    feed = await flows.call(w, "GET", "/announcements/feed", as_user="volunteer")
    assert feed["unread_count"] == 0
    assert (
        await flows.call(w, "GET", "/announcements/" + first["id"], as_user="volunteer")
    )["is_unread"] is False


async def test_managers_outside_the_audience_are_not_readers(announcements):  # noqa: F811
    w = announcements
    volunteer_role = await w["db"].scalar(select(Role).where(Role.code == "VOLUNTEER"))
    row = await publish(w, target_all=False, role_ids=[str(volunteer_role.id)])
    path = "/announcements/" + row["id"]
    response = await w["client"].post(
        "/api/v1" + path + "/read", headers=w["headers"]["admin"]
    )
    assert response.status_code == 204
    receipts = (
        await w["db"].scalars(
            select(AnnouncementReceipt).where(
                AnnouncementReceipt.announcement_id == uuid.UUID(row["id"])
            )
        )
    ).all()
    assert receipts == []
    assert (await flows.call(w, "GET", path))["read_count"] == 0
    feed = await flows.call(w, "GET", "/announcements/feed")
    assert all(item["id"] != row["id"] for item in feed["recent"])
    response = await w["client"].post(
        "/api/v1" + path + "/read", headers=w["headers"]["applicant"]
    )
    assert response.status_code == 404


async def test_attachments_can_be_previewed_in_the_app(announcements):  # noqa: F811
    w = announcements
    file_id = await flows.ready_document(
        w, as_user="admin", purpose="ANNOUNCEMENT_ATTACHMENT"
    )
    row = await publish(w, attachment_file_ids=[file_id])
    path = "/announcements/{}/attachments/{}".format(
        row["id"], row["attachments"][0]["id"]
    )
    for query in ("", "?preview=true"):
        result = await flows.call(w, "GET", path + query, as_user="volunteer")
        assert result["download_url"]
