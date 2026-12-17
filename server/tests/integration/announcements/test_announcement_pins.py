import uuid
from datetime import timedelta

from app.modules.announcements.models import Announcement
from app.modules.files.constants import FileStatus
from app.modules.files.models import File
from app.modules.onboarding.services.common import now
from app.modules.users.models import User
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


async def backdate(w, row, days: int) -> None:
    model = await w["db"].get(Announcement, uuid.UUID(row["id"]))
    model.published_at = now() - timedelta(days=days)
    await w["db"].commit()


async def test_news_from_before_sign_up_is_readable_but_not_new(announcements):  # noqa: F811
    w = announcements
    before = await publish(w, title="Before joining")
    await backdate(w, before, 3)
    user = await w["db"].get(User, w["users"]["volunteer"])
    user.created_at = now() - timedelta(days=1)
    await w["db"].commit()
    after = await publish(w, title="After joining")

    feed = await flows.call(w, "GET", "/announcements/feed", as_user="volunteer")
    assert feed["unread_count"] == 1
    assert feed["latest_unread"]["id"] == after["id"]
    listing = await flows.call(w, "GET", "/announcements", as_user="volunteer")
    assert {item["title"]: item["is_unread"] for item in listing} == {
        "Before joining": False,
        "After joining": True,
    }
    detail = await flows.call(
        w, "GET", "/announcements/" + before["id"], as_user="volunteer"
    )
    assert detail["is_unread"] is False
    marked = await flows.call(w, "POST", "/announcements/read-all", as_user="volunteer")
    assert marked == {"marked": 1}


async def test_pins_lead_the_list_until_they_end(announcements):  # noqa: F811
    w = announcements
    pinned = await publish(w, title="Code of conduct", is_pinned=True)
    await backdate(w, pinned, 60)
    await publish(w, title="This week")
    assert pinned["is_pinned"] is True and pinned["pinned_until"] is None

    listing = await flows.call(w, "GET", "/announcements", as_user="volunteer")
    assert [item["title"] for item in listing] == ["Code of conduct", "This week"]
    assert listing[0]["is_pinned"] is True
    feed = await flows.call(w, "GET", "/announcements/feed", as_user="volunteer")
    assert [item["title"] for item in feed["pinned"]] == ["Code of conduct"]
    assert [item["title"] for item in feed["recent"]] == ["This week"]
    # Pinned or not, news older than the unread window is not new.
    assert feed["pinned"][0]["is_unread"] is False

    path = "/announcements/" + pinned["id"]
    await flows.call(
        w,
        "PATCH",
        path,
        update_payload(
            title="Code of conduct",
            is_pinned=True,
            pinned_until=(now() - timedelta(hours=1)).isoformat(),
        ),
        expected=422,
    )
    until = now() + timedelta(days=7)
    edited = await flows.call(
        w,
        "PATCH",
        path,
        update_payload(
            title="Code of conduct", is_pinned=True, pinned_until=until.isoformat()
        ),
    )
    assert edited["pinned_until"] and edited["is_pinned"] is True
    # Moving a pin is not an edit readers need to know about.
    assert edited["edited_at"] is None

    model = await w["db"].get(Announcement, uuid.UUID(pinned["id"]))
    model.pinned_until = now() - timedelta(minutes=1)
    await w["db"].commit()
    listing = await flows.call(w, "GET", "/announcements", as_user="volunteer")
    assert [item["title"] for item in listing] == ["This week", "Code of conduct"]
    assert listing[1]["is_pinned"] is False
    feed = await flows.call(w, "GET", "/announcements/feed", as_user="volunteer")
    assert feed["pinned"] == []

    unpinned = await flows.call(
        w, "PATCH", path, update_payload(title="Code of conduct", is_pinned=False)
    )
    assert unpinned["is_pinned"] is False and unpinned["pinned_until"] is None
    archived = await flows.call(w, "POST", path + "/archive")
    assert archived["is_pinned"] is False


async def test_editing_adds_and_removes_attachments(announcements):  # noqa: F811
    w = announcements
    first = await flows.ready_document(
        w, as_user="admin", purpose="ANNOUNCEMENT_ATTACHMENT"
    )
    row = await publish(w, attachment_file_ids=[first])
    path = "/announcements/" + row["id"]
    old = row["attachments"][0]

    second = await flows.ready_document(
        w, as_user="admin", purpose="ANNOUNCEMENT_ATTACHMENT"
    )
    edited = await flows.call(
        w,
        "PATCH",
        path,
        {
            **update_payload(),
            "attachment_file_ids": [second],
            "remove_attachment_ids": [old["id"]],
        },
    )
    assert [item["file_id"] for item in edited["attachments"]] == [second]
    assert edited["edited_at"]
    retired = await w["db"].get(File, uuid.UUID(first), populate_existing=True)
    assert retired.status == FileStatus.DELETED and retired.deleted_at
    attached = await w["db"].get(File, uuid.UUID(second), populate_existing=True)
    assert attached.is_temporary is False

    await flows.call(
        w,
        "PATCH",
        path,
        {**update_payload(), "remove_attachment_ids": [old["id"]]},
        expected=422,
    )
    third = await flows.ready_document(
        w, as_user="admin", purpose="ANNOUNCEMENT_ATTACHMENT"
    )
    added = await flows.call(
        w, "POST", path + "/attachments", {"file_id": third}, expected=201
    )
    assert len(added["attachments"]) == 2
