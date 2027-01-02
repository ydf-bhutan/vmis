"""Administrators change the platform guides, and Vimo's search follows at once."""

import json
import uuid

import pytest
from sqlalchemy import func, select

from app.core.config import get_settings
from app.modules.assistant.guidance.catalog import GUIDES
from app.modules.audit.models import AuditOutbox
from app.modules.knowledge.models import KnowledgeGuide, KnowledgeGuideVector
from app.modules.knowledge.schemas.guide import GuideUpdate
from app.modules.knowledge.services import guide_editing, guide_index
from app.modules.knowledge.services import guides as service
from tests.support import onboarding as flows

pytestmark = pytest.mark.asyncio
PATH = "/api/v1/knowledge/guides"
PASSWORD = "account.change_password"
EVERYTHING = {
    permission
    for guide in GUIDES
    for permission in (*guide.permissions, *guide.any_permissions)
}
TEXT = "Open Security, then use the blue marmot button to choose a new password."


async def call(w, method, path="", body=None, *, user="admin", expected=200):
    response = await w["client"].request(
        method, PATH + path, json=body, headers=w["headers"][user]
    )
    assert response.status_code == expected, response.text
    return response.json()


def change(**changes):
    return {
        "title": "Change your password",
        "content": TEXT,
        "is_active": True,
        "revision": 0,
        **changes,
    }


async def find(sessions, question, permissions=EVERYTHING, vector=None):
    async with sessions() as db:
        usable = await service.usable_guides(db, permissions)
        found = await service.search_guides(db, usable.values(), question, vector)
    return [guide.id for guide in found]


@pytest.mark.usefixtures("workflow")
class TestApi:
    pytestmark = flows.pytestmark

    async def test_edit_switch_off_and_restore(self, workflow):
        w = workflow
        original = (await call(w, "GET", f"/{PASSWORD}"))["data"]
        assert original["state"] == "ORIGINAL" and original["revision"] == 0
        assert original["url"] == "/dashboard/settings/security"
        assert original["content"] == original["original_content"]

        edited = (await call(w, "PUT", f"/{PASSWORD}", change()))["data"]
        assert edited["state"] == "EDITED" and edited["revision"] == 1
        assert edited["content"] == TEXT and edited["updated_by_name"]
        # Someone who opened the page earlier cannot overwrite this.
        await call(w, "PUT", f"/{PASSWORD}", change(), expected=409)
        # Saving the same text again changes nothing.
        same = (await call(w, "PUT", f"/{PASSWORD}", change(revision=1)))["data"]
        assert same["revision"] == 1

        off = change(revision=1, is_active=False)
        assert (await call(w, "PUT", f"/{PASSWORD}", off))["data"]["state"] == "OFF"
        found = await call(w, "GET", "?state=OFF")
        assert [item["id"] for item in found["data"]] == [PASSWORD]

        restored = (await call(w, "POST", f"/{PASSWORD}/restore", {"revision": 2}))[
            "data"
        ]
        # Restoring the text does not switch the guide on.
        assert restored["state"] == "OFF" and not restored["is_edited"]
        assert restored["content"] == original["content"]

        events = list(
            await w["db"].scalars(
                select(AuditOutbox.payload)
                .where(AuditOutbox.payload["entity_type"].astext == "knowledge_guide")
                .order_by(AuditOutbox.payload["action"].astext)
            )
        )
        assert {event["action"] for event in events} == {
            "knowledge_guide_updated",
            "knowledge_guide_restored",
        }
        assert "marmot" not in json.dumps(events)

    async def test_a_new_vmis_text_is_offered_and_can_be_declined(self, workflow):
        w = workflow
        await call(w, "PUT", f"/{PASSWORD}", change())
        row = await w["db"].scalar(select(KnowledgeGuide))
        row.base_version -= 1
        await w["db"].flush()
        waiting = await call(w, "GET", "?state=UPDATE_AVAILABLE")
        assert [item["id"] for item in waiting["data"]] == [PASSWORD]
        kept = (await call(w, "PUT", f"/{PASSWORD}", change(revision=1)))["data"]
        assert kept["state"] == "EDITED" and not kept["has_update"]

    async def test_the_list_is_searched_grouped_and_paged(self, workflow):
        w = workflow
        first = await call(w, "GET", "?page_size=10")
        assert first["meta"]["total_items"] == len(GUIDES)
        assert len(first["data"]) == 10
        group = await call(w, "GET", "?group=CATALOGS&page_size=50")
        assert {item["group"] for item in group["data"]} == {"CATALOGS"}
        words = await call(w, "GET", "?search=PASSWORD%20change")
        assert PASSWORD in {item["id"] for item in words["data"]}

    async def test_only_knowledge_managers_may_change_guides(self, workflow):
        w = workflow
        other = next(name for name in w["headers"] if name != "admin")
        await call(w, "GET", user=other, expected=403)
        await call(w, "PUT", f"/{PASSWORD}", change(), user=other, expected=403)
        await call(w, "PUT", "/unknown.guide", change(), expected=404)
        await call(w, "PUT", f"/{PASSWORD}", change(content="Short"), expected=422)
        rows = await w["db"].scalar(select(func.count()).select_from(KnowledgeGuide))
        assert rows == 0


@pytest.mark.parametrize(
    ("question", "permissions", "expected"),
    [
        ("How do I change my password?", set(), PASSWORD),
        (
            "submit feedback for an event I attended",
            {"activities.read", "registrations.create"},
            "participation.feedback",
        ),
        (
            "mark or correct volunteer attendance",
            {"events.read", "registrations.read", "checkins.record"},
            "events.attendance",
        ),
        (
            "verify volunteer consent documents",
            {"volunteers.consents.read_scoped"},
            "onboarding.consent_review",
        ),
        (
            "prepare consolidated Dzongkhag report",
            {"reports.read"},
            "reports.consolidated",
        ),
    ],
)
async def test_words_find_the_right_guide(worker, question, permissions, expected):
    sessions, _ = worker
    assert (await find(sessions, question, permissions))[0] == expected


async def test_guides_for_other_pages_are_never_found(worker):
    sessions, _ = worker
    question = "mark or correct volunteer attendance"
    assert "events.attendance" in await find(sessions, question)
    assert "events.attendance" not in await find(sessions, question, {"events.read"})


async def test_an_edit_or_switch_changes_the_search_at_once(worker):
    sessions, actor = worker

    async def save(**changes):
        async with sessions() as db:
            await guide_editing.update_guide(
                db, actor, PASSWORD, GuideUpdate(**change(**changes))
            )

    assert PASSWORD not in await find(sessions, "marmot")
    await save()
    assert await find(sessions, "marmot") == [PASSWORD]
    await save(revision=1, is_active=False)
    assert await find(sessions, "marmot") == []


async def test_the_worker_learns_the_meaning_of_new_texts(worker, monkeypatch):
    sessions, actor = worker
    settings = get_settings()
    texts: list[str] = []

    async def embed(_client, _settings, batch, *, query):
        assert not query
        texts.extend(batch)
        # Every text gets its own direction.
        return [
            [float(place == texts.index(text)) for place in range(768)]
            for text in batch
        ]

    class Broker:
        def __init__(self):
            self.sent = []

        def send_task(self, name, *, queue, expires):
            assert queue.endswith(".knowledge")
            self.sent.append(name)

    monkeypatch.setattr(guide_index, "embed", embed)
    monkeypatch.setattr(guide_index, "_next_check", 0.0)
    broker = Broker()
    assert await guide_index.request_guide_index(sessions, settings, broker)
    # At most one look a minute.
    assert not await guide_index.request_guide_index(sessions, settings, broker)
    assert broker.sent == [guide_index.TASK_NAME]

    assert await guide_index.index_guides(sessions, settings) == len(GUIDES)
    assert await guide_index.index_guides(sessions, settings) == 0
    guide = next(guide for guide in GUIDES if guide.id == PASSWORD)
    direction = texts.index(f"{guide.title}\n{guide.content}")
    vector = [float(place == direction) for place in range(768)]
    assert (await find(sessions, "zzz", vector=vector))[0] == PASSWORD

    async with sessions() as db:
        await guide_editing.update_guide(
            db, actor, PASSWORD, GuideUpdate(**change(content=f"{TEXT} {uuid.uuid4()}"))
        )
    assert await guide_index.index_guides(sessions, settings) == 1
    async with sessions() as db:
        stored = await db.scalar(select(func.count()).select_from(KnowledgeGuideVector))
    assert stored == len(GUIDES)
    monkeypatch.setattr(guide_index, "_next_check", 0.0)
    assert not await guide_index.request_guide_index(sessions, settings, broker)
